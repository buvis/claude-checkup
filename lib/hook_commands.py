"""Read the script targets of a hook command, in shell form and in exec form."""

from __future__ import annotations

import os
import posixpath
import re
import shlex
from itertools import dropwhile
from pathlib import Path

_UNRECOGNIZED = "compound command or unrecognized launcher"
UNEXPANDED = "single-quoted variable is not expanded"
NO_SHELL = "no shell expands ~ or $HOME in exec form"

_SHELL_SYNTAX = frozenset(";&|<>()`\n\\")
_INTERPRETERS = frozenset(("python", "python3", "node", "bun", "bash", "sh", "zsh"))
_SHELLS = frozenset(("bash", "sh", "zsh"))
_COMMAND_OPTION = re.compile(r"-[A-Za-z]*c[A-Za-z]*")
_SCRIPT_SUFFIXES = (".sh", ".bash", ".py", ".mjs", ".js", ".cjs", ".ts")
_ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=")
_QUOTED = re.compile(r""""[^"]*"|'([^']*)'""")
_PART_BREAK = re.compile(r"""[\s="']+""")
_SCRIPT_BREAK = re.compile(r"""[\s="';&|<>()`]+""")
_PROGRAM_END = re.compile(r"[;&|<>()`]")
_URL = re.compile(r"""[A-Za-z][\w+.-]*://[^\s"';|<>()`]*""")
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


def _skip_env(words: list[str]) -> tuple[list[str], int]:
    """Return ([the env word] or [], index of the program word)."""
    start = _skip_assignments(words, 0)
    if start < len(words) and posixpath.basename(words[start]) == "env":
        return [words[start]], _skip_assignments(words, start + 1)
    return [], start


def _cut_argument(word: str) -> str:
    return _ARGUMENT.split(word, maxsplit=1)[0]


def _is_address(target: str) -> bool:
    return "@" in target.split("/", 1)[0]


def _launch_targets(command: str, words: list[str]) -> list[tuple[str, str, str | None]]:
    """Return (raw word, target, unverified reason) for the programs a plain command launches.

    The target is empty when the cut leaves no path; the raw word still counts as launched.
    """
    env, start = _skip_env(words)
    head = words[start:start + 2]
    literal = [span for span in _QUOTED.findall(command) if "$" in span]

    def path_target(word: str) -> tuple[str, str, str | None]:
        target = _cut_argument(word)
        reason = None if target == word else _UNRECOGNIZED
        if any(span in word for span in literal):
            reason = UNEXPANDED
        return word, target if "/" in target else "", reason

    found = [path_target(word) for word in env + head[:1] if "/" in word]
    program = posixpath.basename(head[0]) if head else ""
    if program in _INTERPRETERS and len(head) > 1:
        if head[1].startswith("-"):
            found.append((head[0], program, _UNRECOGNIZED))
        elif "/" in head[1]:
            found.append(path_target(head[1]))
    return [entry for entry in found if not _URL.search(entry[1])]


def _script_parts(word: str, skip_excluded: bool) -> list[str]:
    """Script-like parts of a word, with its URLs removed first."""
    return [part for part in _SCRIPT_BREAK.split(_URL.sub(" ", word))
            if part.endswith(_SCRIPT_SUFFIXES) and not (skip_excluded and is_excluded(part))]


def _first_program(words: list[str]) -> str:
    """The first program of a shell command, cut at shell syntax and without quotes."""
    _, start = _skip_env(words)
    if start >= len(words):
        return ""
    program = _PROGRAM_END.split(_URL.sub(" ", words[start]), maxsplit=1)[0]
    return program.replace('"', "").replace("'", "")


def command_targets(command: str, skip_excluded: bool = True) -> dict[str, str | None]:
    """Map each script target in a shell-form hook command to its unverified reason."""
    words, plain = _split_command(command)
    launched = _launch_targets(command, words) if plain else []
    targets = {target: reason for raw, target, reason in launched
               if target and not (skip_excluded and is_excluded(raw))}
    launch_words = {raw for raw, _, _ in launched}
    for word in words:
        if word in launch_words or (skip_excluded and is_excluded(word)):
            continue
        for part in _script_parts(word, skip_excluded):
            targets.setdefault(part, _UNRECOGNIZED)
    program = "" if plain else _first_program(words)
    target = _cut_argument(program)
    if "/" in target and not (skip_excluded and is_excluded(program)):
        targets.setdefault(target, _UNRECOGNIZED)
    return {target: reason for target, reason in targets.items() if not _is_address(target)}


def exec_targets(command: str, args: list[str], skip_excluded: bool = True) -> dict[str, str | None]:
    """Like command_targets for exec form: every word is literal and is never split by a shell."""
    launched = _launch_targets("", [command, *args])
    targets = {target: reason for raw, target, reason in launched
               if target and not (skip_excluded and is_excluded(raw))}
    launch_words = {raw for raw, _, _ in launched}
    words = [command, *args]
    _, start = _skip_env(words)
    from_shell = dropwhile(lambda word: posixpath.basename(word) not in _SHELLS, words[start:])
    command_string = any(_COMMAND_OPTION.fullmatch(word) for word in from_shell)
    for word in args:
        if (word in launch_words or not word.endswith(_SCRIPT_SUFFIXES)
                or (skip_excluded and is_excluded(word))):
            continue
        head = _cut_argument(word)
        whole = (head.startswith(("/", "~/", "$")) and not _URL.search(head)
                 and not _SHELL_SYNTAX.intersection(head))
        for part in [head] if whole and not command_string else _script_parts(word, skip_excluded):
            targets.setdefault(part, _UNRECOGNIZED)
    return {target: NO_SHELL if _HOME.search(target) else reason
            for target, reason in targets.items() if not _is_address(target)}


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
