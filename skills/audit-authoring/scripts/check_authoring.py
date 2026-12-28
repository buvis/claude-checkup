"""Deterministic authoring checks over personal and active plugin skills."""

from __future__ import annotations

import argparse
import ast
import errno
import json
import os
import re
import shlex
import stat
import sys
from collections.abc import Iterator
from dataclasses import replace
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


def _read_text(path: Path, errors: str = "strict") -> str:
    """read_text that refuses a named pipe or device, which could block forever."""
    if not stat.S_ISREG(path.stat().st_mode):
        raise OSError(errno.EINVAL, "not a regular file", str(path))
    return path.read_text(encoding="utf-8", errors=errors)


def _installed(config: Path) -> dict:
    """The install manifest, read only if it is a regular file."""
    from plugins import read_installed_plugins

    if not os.path.isfile(config / "plugins" / "installed_plugins.json"):
        return {}
    return read_installed_plugins(config)


def _body(skill_dir: Path) -> list[tuple[int, str]]:
    """Numbered SKILL.md lines after the frontmatter; [] if it cannot be read."""
    try:
        text = _read_text(skill_dir / "SKILL.md", "replace")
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
    from plugins import enumerate_plugins

    found: list[tuple[Path, Path | None]] = [
        (skill.parent, None) for skill in sorted(config.glob("skills/*/SKILL.md"))
    ]
    cache = config / "plugins" / "cache"
    for info in enumerate_plugins(cache, _installed(config)):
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
    """Paths the SKILL.md code names that do not exist."""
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
    return found


def _changelog_findings(skill_dir: Path) -> list[Finding]:
    """A changelog kept inside the skill folder."""
    from findings import Finding

    found: list[Finding] = []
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


def _note(title: str, file: Path | None = None) -> Finding:
    from findings import Finding

    path = None if file is None else str(file)
    return Finding(severity="INFO", title=title, file=path, audit="authoring")


def _read_settings(config: Path) -> object:
    """Parsed settings.json: {} if it is missing, None if it cannot be read."""
    try:
        return json.loads(_read_text(config / "settings.json"))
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
        tree = ast.parse(_read_text(hook))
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
    return _deny_words(config, _read_settings(config))


def _deny_words(config: Path, settings: object) -> tuple[dict[str, str], list[Finding]]:
    """`deny_words` over an already parsed settings.json."""
    from plugins import enumerate_plugins

    notes: list[Finding] = []
    listed = _settings_words(settings)
    if listed is None:
        title = "settings.json unreadable; its deny rules are not checked"
        notes.append(_note(title, config / "settings.json"))
    words = dict.fromkeys(listed or [], "settings")
    cache = config / "plugins" / "cache"
    for info in enumerate_plugins(cache, _installed(config)):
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


def listing_budget(
    skills: list[tuple[str, str]], fraction: float, model: str | None
) -> list[Finding]:
    """Whether the (name, text) pairs of the listed skills fit the listing budget."""
    from context_window import listing_base
    from findings import Finding
    from skill_listing import listing_size

    if not skills:
        return []
    size = listing_size(skills)
    # A huge fraction makes the product infinite, which round() refuses.
    budget = round(min(fraction * listing_base(model), sys.maxsize))
    if size <= budget:
        return []
    return [
        Finding(
            severity="MEDIUM",
            title=f"the skill listing needs {size} characters, "
            f"its budget is {budget} (estimate)",
            fix="shorten descriptions, hide a skill with "
            "disable-model-invocation: true, or raise skillListingBudgetFraction; "
            "/doctor shows the estimate of Claude Code",
            audit="authoring",
        )
    ]


def _budget_findings(
    config: Path, settings: object, skills: list[tuple[str, str]]
) -> list[Finding]:
    """The budget check against settings.json; nothing if that was not readable."""
    from context_window import configured_model

    # The deny check has already noted a settings.json of the wrong shape.
    if not isinstance(settings, dict):
        return []
    value = settings.get("skillListingBudgetFraction", 0.01)
    if type(value) not in (int, float) or not 0 < value < float("inf"):
        title = "listing budget setting is invalid"
        return [_note(title, config / "settings.json")]
    model, _ = configured_model([(str(config / "settings.json"), settings)])
    return listing_budget(skills, value, model)


def _listed_skills(
    skills: list[tuple[Path, Path | None]],
) -> tuple[list[tuple[str, str]], int]:
    """Name and text of each listed skill, and how many could not be read."""
    from frontmatter import DOCUMENT, typed_fields
    from skill_listing import listed_text

    found: list[tuple[str, str]] = []
    unreadable = 0
    for skill_dir, plugin_root in skills:
        try:
            text = _read_text(skill_dir / "SKILL.md", "replace")
        except OSError:
            unreadable += 1
            continue
        values, too_complex = typed_fields(text)
        if values is None or {"description", DOCUMENT}.intersection(too_complex):
            unreadable += 1
            continue
        listed = listed_text(values, too_complex)
        if listed is None:
            continue
        if {"when_to_use", "disable-model-invocation"}.intersection(too_complex):
            unreadable += 1  # what was read still counts, as a lower bound
        # The plugin root is <plugin name>/<version>.
        prefix = "" if plugin_root is None else f"{plugin_root.parent.name}:"
        found.append((prefix + skill_dir.name, listed))
    return found, unreadable


def _manifest_notes(config: Path) -> list[Finding]:
    """A note when plugins are cached but the install manifest cannot be used."""
    from plugins import enumerate_plugins

    if not enumerate_plugins(config / "plugins" / "cache", {}):
        return []
    manifest = config / "plugins" / "installed_plugins.json"
    try:
        data = json.loads(_read_text(manifest))
    except (OSError, ValueError, RecursionError):
        data = None
    # `read_installed_plugins` returns {} for a broken and for an empty manifest.
    if isinstance(data, dict) and isinstance(data.get("plugins", {}), dict):
        return []
    title = "plugin manifest unreadable; plugin skills and aegis rules are not checked"
    return [_note(title, manifest)]


def run(config: Path) -> dict:
    """Every authoring check over the skills of one config dir."""
    from findings import SEVERITIES, sort_findings, to_dict

    settings = _read_settings(config)
    words, findings = _deny_words(config, settings)
    findings += _manifest_notes(config)
    skills = discover_skills(config)
    for skill_dir, plugin_root in skills:
        found = dead_references(skill_dir, plugin_root)
        found += _changelog_findings(skill_dir)
        found += non_executable_scripts(skill_dir, plugin_root)
        found += denied_instructions(skill_dir, words)
        if plugin_root is not None:
            # An installed plugin is a cached copy: a local edit is lost on update.
            fix = "report it to the source repo of the plugin"
            found = [replace(f, fix=fix) for f in found]
        findings += found
    listed, unreadable = _listed_skills(skills)
    findings += _budget_findings(config, settings, listed)
    if unreadable:
        title = f"{unreadable} skill descriptions unreadable, not fully counted"
        findings.append(_note(title))

    ordered = sort_findings(findings)
    summary = {sev: sum(1 for f in ordered if f.severity == sev) for sev in SEVERITIES}
    return {
        "audit": "authoring",
        "scanned": {"config_dir": str(config), "skills": len(skills)},
        "findings": [to_dict(f) for f in ordered],
        "summary": summary,
    }


def main() -> int:
    from claude_paths import config_dir

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--config",
        type=Path,
        default=config_dir(),
        help="Claude config dir (default: $CLAUDE_CONFIG_DIR or ~/.claude)",
    )
    args = parser.parse_args()
    json.dump(run(args.config), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
