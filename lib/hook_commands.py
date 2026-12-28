"""Read the script targets of a hook command, in shell form and in exec form."""

from __future__ import annotations

import os
import posixpath
import re
import shlex
from pathlib import Path

_UNRECOGNIZED = "compound command or unrecognized launcher"
UNEXPANDED = "single-quoted variable is not expanded"
NO_SHELL = "no shell expands ~ or $HOME in exec form"

_SHELL_SYNTAX = frozenset(";&|<>()`\n\\")
_INTERPRETERS = frozenset(("python", "python3", "node", "bun", "bash", "sh", "zsh"))
_SHELLS = frozenset(("bash", "sh", "zsh"))
_COMMAND_OPTION = re.compile(r"-[A-Za-z]*c[A-Za-z]*")
_VALUE_OPTION = re.compile(r"[-+][A-Za-z]*[oO]")
_SCRIPT_SUFFIXES = (".sh", ".bash", ".py", ".mjs", ".js", ".cjs", ".ts")
_ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=")
_OPTION_NAME = re.compile(r"^[\w-]+=")
_QUOTED = re.compile(r""""[^"]*"|'([^']*)'""")
_PART_BREAK = re.compile(r"""[\s="']+""")
_SCRIPT_BREAK = re.compile(r"""[\s="';&|<>()`]+""")
# A raw word with its quotes, or one shell operator; an open quote matches neither.
_TOKEN = re.compile(r"""(?:"(?:[^"\\]|\\.)*"|'[^']*'|\\.|[^\s"'\\;&|<>()`])+|[;&|<>()`\n]""", re.DOTALL)
_URL = re.compile(r"[A-Za-z][\w+.-]*://\S*")
_PATH_START = re.compile(r"(?:~|\.\.?|\$[^\s/]+)?/")
# An address, a command substitution, shell syntax behind a script, an operator beside whitespace,
# or a new path or assignment behind whitespace: the text is not one path.
_NO_PATH = re.compile(
    r"://|\$\(|`|\.(?:sh|bash|py|[mc]?js|ts)[;&|<>()]"
    r"|\s(?:(?:~|\.\.?|\$\{?(?:HOME|CLAUDE_CONFIG_DIR|CLAUDE_PROJECT_DIR)\}?)?/|[|;]|[A-Za-z_]\w*=)|[|;]\s|&&"
)
# The newlines, env words and assignments in front of the first program. A value is text, then
# substitutions; text behind a substitution would be read as the program, so it ends the prefix.
_PREFIX = re.compile(
    r"""\s*(?:(?:(?:[\w.~/-]*/)?env|[A-Za-z_]\w*="""
    r"""(?:[^\s"'\\;&|<>()`$]|\$(?!\()|"(?:[^"\\]|\\.)*"|'[^']*')*"""
    r"""(?:\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`)*)[ \t]+)*"""
)
_HOME = re.compile(r"~|\$HOME(?!\w)|\$\{HOME\}")
_VARIABLE = re.compile(r"\$(?:\{(HOME|CLAUDE_CONFIG_DIR|CLAUDE_PROJECT_DIR)\}"
                       r"|(HOME|CLAUDE_CONFIG_DIR|CLAUDE_PROJECT_DIR)(?!\w))")
_UNCHECKABLE = frozenset('"$*?[{<')
# The whitespace that ends a path: behind a script suffix, or before an option.
_ARGUMENT = re.compile(
    r"(?<=\.sh)\s|(?<=\.bash)\s|(?<=\.py)\s|(?<=\.mjs)\s|(?<=\.js)\s|(?<=\.cjs)\s|(?<=\.ts)\s|\s(?=-)"
)


def is_excluded(raw: str, dependency: bool = False) -> bool:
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


def _split_command(command: str) -> tuple[list[list[str]], bool]:
    """Return (raw words of each simple command, plain); only a plain command's words can be checked."""
    plain = not _SHELL_SYNTAX.intersection(command)
    try:
        shlex.split(command)
    except ValueError:
        plain = False
    commands: list[list[str]] = [[]]
    for token in _TOKEN.findall(command):
        if token in _SHELL_SYNTAX:
            commands.append([])
        else:
            commands[-1].append(token)
    return commands, plain


def _skip_assignments(words: list[str], start: int) -> int:
    while start < len(words) and _ASSIGNMENT.match(words[start]):
        start += 1
    return start


def _skip_env(words: list[str]) -> tuple[list[int], int]:
    """Return ([index of the env word] or [], index of the program word)."""
    start = _skip_assignments(words, 0)
    if start < len(words) and posixpath.basename(words[start]) == "env":
        return [start], _skip_assignments(words, start + 1)
    return [], start


def _cut_argument(word: str) -> str:
    return _ARGUMENT.split(word, maxsplit=1)[0]


def _is_address(target: str) -> bool:
    return "@" in target.split("/", 1)[0]


def _launch_targets(words: list[str], unexpanded: set[int]) -> list[tuple[int, str, str | None]]:
    """Return (word index, target, unverified reason) for the programs a plain command launches.

    The target is empty when the cut leaves no path; the word still counts as launched.
    """
    env, start = _skip_env(words)

    def path_target(index: int) -> tuple[int, str, str | None]:
        target = _cut_argument(words[index])
        reason = None if target == words[index] else _UNRECOGNIZED
        if index in unexpanded:
            reason = UNEXPANDED
        return index, target if "/" in target else "", reason

    found = [path_target(index) for index in [*env, start] if index < len(words) and "/" in words[index]]
    if start + 1 < len(words) and posixpath.basename(words[start]) in _INTERPRETERS:
        if words[start + 1].startswith("-"):
            found.append((start, posixpath.basename(words[start]), _UNRECOGNIZED))
        elif "/" in words[start + 1]:
            found.append(path_target(start + 1))
    return [entry for entry in found if not _URL.search(entry[1])]


def _first_program(words: list[str]) -> list[tuple[int, str, str | None]]:
    """Like _launch_targets for a command that is not plain: only its first program."""
    _, start = _skip_env(words)
    target = _cut_argument(words[start]) if start < len(words) else ""
    return [(start, target, _UNRECOGNIZED)] if "/" in target and not _NO_PATH.search(target) else []


def _script_parts(word: str, skip_excluded: bool) -> list[str]:
    """The path that a word starts with, or the script-like parts of its text without URLs."""
    word = _OPTION_NAME.sub("", word)
    head = _cut_argument(word)
    is_script = head.endswith(_SCRIPT_SUFFIXES)
    if _PATH_START.match(head) and not _NO_PATH.search(head):
        parts = [head] if is_script or word.endswith(_SCRIPT_SUFFIXES) else []
    else:
        text = head if is_script and not _SCRIPT_BREAK.search(head) else word
        parts = [part for part in _SCRIPT_BREAK.split(_URL.sub(" ", text)) if part.endswith(_SCRIPT_SUFFIXES)]
    return [part for part in parts if not (skip_excluded and is_excluded(part))]


def _word_targets(
    words: list[str], launched: list[tuple[int, str, str | None]], skip_excluded: bool
) -> dict[str, str | None]:
    """The launched targets, then the script-like parts of the other words."""
    kept = [index for index, word in enumerate(words) if not (skip_excluded and is_excluded(word))]
    targets = {target: reason for index, target, reason in launched if target and index in kept}
    launch_words = {index for index, _, _ in launched}
    for index in kept:
        if index not in launch_words:
            for part in _script_parts(words[index], skip_excluded):
                targets.setdefault(part, _UNRECOGNIZED)
    return {target: reason for target, reason in targets.items() if not _is_address(target)}


def _take_command_string(words: list[str], skip_excluded: bool) -> tuple[list[str], dict[str, str | None]]:
    """Return (the other words, the targets in the text that a shell's -c runs)."""
    _, start = _skip_env(words)
    while start < len(words) and posixpath.basename(words[start]) not in _SHELLS:
        start += 1
    start += 1
    runs_text = False
    while start < len(words) and words[start].startswith(("-", "+")):
        runs_text = runs_text or bool(_COMMAND_OPTION.fullmatch(words[start]))
        start += 2 if _VALUE_OPTION.fullmatch(words[start]) else 1
    if not runs_text or start >= len(words):
        return words, {}
    inner = command_targets(words[start], skip_excluded)
    return words[:start] + words[start + 1:], {target: reason or _UNRECOGNIZED for target, reason in inner.items()}


def command_targets(command: str, skip_excluded: bool = True) -> dict[str, str | None]:
    """Map each script target in a shell-form hook command to its unverified reason."""
    commands, plain = _split_command(command)
    first = len(_split_command(_PREFIX.match(command)[0])[0]) - 1
    targets: dict[str, str | None] = {}
    for position, raw_words in enumerate(commands):
        words, in_string = _take_command_string([shlex.split(raw)[0] for raw in raw_words], skip_excluded)
        if plain:
            launched = _launch_targets(words, {index for index, raw in enumerate(raw_words)
                                               if any("$" in span for span in _QUOTED.findall(raw))})
        else:
            launched = _first_program(words) if position == first else []
        for target, reason in {**_word_targets(words, launched, skip_excluded), **in_string}.items():
            targets.setdefault(target, reason)
    return targets


def exec_targets(command: str, args: list[str], skip_excluded: bool = True) -> dict[str, str | None]:
    """Like command_targets for exec form: every word is literal, only a shell's -c text is split."""
    words, in_string = _take_command_string([command, *args], skip_excluded)
    # Only an argument that ends in a script suffix is searched; an empty target skips the others.
    skipped = [(index, "", None) for index, word in enumerate(words)
               if index == 0 or not word.endswith(_SCRIPT_SUFFIXES)]
    targets = _word_targets(words, _launch_targets(words, set()) + skipped, skip_excluded)
    return {**{target: NO_SHELL if _HOME.search(target) else reason for target, reason in targets.items()},
            **in_string}


def script_paths(target: str, config: Path, project_dir: Path | None) -> tuple[Path, ...]:
    """The paths where a script target can be, the real home first; empty when it cannot be checked."""
    home = os.path.expanduser("~")
    values = {"HOME": home, "CLAUDE_CONFIG_DIR": str(config)}
    if project_dir is not None:
        values["CLAUDE_PROJECT_DIR"] = str(project_dir)
    expanded = _VARIABLE.sub(lambda found: values.get(found[1] or found[2], found[0]), target)
    if expanded.startswith("~/"):
        expanded = home + expanded[1:]
    # A "~" that is still in front makes the path relative.
    if not expanded.startswith("/") or _UNCHECKABLE.intersection(expanded):
        return ()
    path = Path(expanded)
    real = Path(home, ".claude")
    own_dir = "CLAUDE_CONFIG_DIR" in target or "CLAUDE_PROJECT_DIR" in target
    if own_dir or (path != real and real not in path.parents):
        return (path,)
    below = path.relative_to(real)
    # A ".." can lead out of .claude again.
    if posixpath.normpath(below).split("/")[0] == "..":
        return (path,)
    return tuple(dict.fromkeys((path, config / below)))
