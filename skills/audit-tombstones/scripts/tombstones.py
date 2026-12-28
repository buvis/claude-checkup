#!/usr/bin/env python3
"""Report retired components that are still on disk or still registered in settings."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import stat
import sys
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from fnmatch import fnmatchcase
from pathlib import Path

# Bootstrap shared lib; fail loud if missing.
_LIB = Path(__file__).resolve().parents[3] / "lib"
if not _LIB.is_dir():
    sys.exit(f"claude-checkup: shared lib not found at {_LIB}")
if str(_LIB) not in sys.path:
    sys.path.insert(0, str(_LIB))

from claude_paths import config_dir
from findings import SEVERITIES, Finding, location, severity_rank

MAX_ENTRIES = 10_000  # directory entries examined per pattern
MAX_MATCHES = 100  # matches kept per pattern
MAX_COMMAND = 4096  # characters of one command or args string examined
MAX_NESTING = 3  # levels of `bash -c '...'` strings opened
MAX_BYTES = 5 * 1024 * 1024  # of one file read

VARIABLES = ("HOME", "CLAUDE_CONFIG_DIR", "CLAUDE_PROJECT_DIR")
_NAMES = "|".join(VARIABLES)
_VARIABLE = re.compile(rf"\$(?:({_NAMES})\b|\{{({_NAMES})\}})", re.ASCII)
_OPERATOR = re.compile(r"[();<>|&]+")
_UNBALANCED_SPLIT = re.compile(r"[\s();<>|&]+")
_MAYBE_SHELL = re.compile(r"[\s\"'();<>|&]")
_PIECE_SPLIT = re.compile(r"[\s=;&|()<>\"'`]+")
_UNCLEAR = re.compile(r"\.\.|[*?\[\]{}$`\\\0]")

HOW_TO_PROCEED = """## How to proceed

1. Remove the settings registration first, then the files: a registered hook without its file fails.
2. If the retirement was reversed, delete the register entry and keep the component.
3. This audit applied nothing: ask the user before any change."""


@dataclass(frozen=True)
class Tombstone:
    name: str
    decided_on: date
    successor: str
    artifacts: tuple[str, ...]


class RegisterError(Exception):
    """The register exists but cannot be used."""


def _finding(severity: str, title: str, fix: str, file: str | None = None) -> Finding:
    return Finding(severity, title, fix, file=file, audit="tombstones")


def _incomplete(problem: str) -> Finding:
    return _finding("INFO", f"tombstone check incomplete: {problem}",
                    "fix the cause and run the audit again")


def _resolve(text: str, dirs: dict[str, str]) -> str:
    """Expand a leading `~` and the known variables, then normalize the path."""
    if text == "~" or text.startswith("~/"):
        text = f"$HOME{text[1:]}"
    path = os.path.normpath(_VARIABLE.sub(lambda match: dirs[match[1] or match[2]], text))
    return path[1:] if path.startswith("//") else path


def known_dirs(config: Path, project_dir: Path) -> dict[str, str]:
    """The directory each known variable stands for."""
    return {"HOME": str(Path.home()), "CLAUDE_CONFIG_DIR": os.path.abspath(config),
            "CLAUDE_PROJECT_DIR": os.path.abspath(project_dir)}


def read_limited(path: Path) -> bytes:
    """A regular file of at most MAX_BYTES bytes; OSError for anything else."""
    # O_NONBLOCK: opening a pipe without a writer must not wait.
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise OSError(f"not a regular file: {path}")
        with open(descriptor, "rb", closefd=False) as stream:
            data = stream.read(MAX_BYTES + 1)
    finally:
        os.close(descriptor)
    if len(data) > MAX_BYTES:
        raise OSError(f"more than {MAX_BYTES} bytes: {path}")
    return data


# --- register ---------------------------------------------------------------


def _pattern_error(pattern: object) -> str | None:
    if not isinstance(pattern, str) or not pattern:
        return "an artifact is not a non-empty string"
    if "\0" in pattern:
        return f"artifact {pattern!r} contains NUL"
    if "**" in pattern:
        return f"artifact {pattern!r} contains **, and there is no recursive search"
    # Only the form matters here, so any absolute directory stands in for the real ones.
    resolved = _resolve(pattern, dict.fromkeys(VARIABLES, "/dir"))
    if "/" in resolved and not resolved.startswith("/"):
        return f"artifact {pattern!r} is a relative path"
    return None


def _entry_error(entry: object) -> str | None:
    """What is wrong with one register entry; None when it is valid."""
    if not isinstance(entry, dict):
        return "not an object"
    if not isinstance(entry.get("name"), str) or not entry["name"]:
        return "name is not a non-empty string"
    if not isinstance(entry.get("successor"), str):
        return "successor is not a string"
    decided_on = entry.get("decided_on")
    if not isinstance(decided_on, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", decided_on):
        return "decided_on is not a YYYY-MM-DD string"
    try:
        date.fromisoformat(decided_on)
    except ValueError:
        return f"decided_on {decided_on} is not a calendar date"
    artifacts = entry.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        return "artifacts is not a non-empty list"
    return next(filter(None, map(_pattern_error, artifacts)), None)


def load_register(path: Path) -> tuple[list[Tombstone], list[Finding]]:
    """Valid entries and one finding per malformed entry; a missing file is empty."""
    try:
        text = read_limited(path).decode("utf-8")
        entries = json.loads(text) if text.strip() else []
    except FileNotFoundError:
        return [], []
    except (OSError, ValueError, RecursionError) as error:
        raise RegisterError(f"cannot use register {path}: {error}") from error
    if not isinstance(entries, list):
        raise RegisterError(f"cannot use register {path}: not a JSON list")
    tombstones, malformed = [], []
    for number, entry in enumerate(entries, start=1):
        problem = _entry_error(entry)
        if problem is None:
            tombstones.append(Tombstone(
                entry["name"], date.fromisoformat(entry["decided_on"]),
                entry["successor"], tuple(entry["artifacts"])))
        else:
            malformed.append(_finding(
                "MEDIUM", f"malformed tombstone #{number}: {problem}",
                "correct the register entry", str(path)))
    return tombstones, malformed


# --- settings ---------------------------------------------------------------


def _registrations(
        settings: object,
) -> Iterator[tuple[str, str, tuple[str, ...] | None] | None]:
    """(event, command, args) per registration; None for each wrong-typed node."""
    if not isinstance(settings, dict):
        yield None
        return
    nodes = [("statusLine", settings.get("statusLine", {}))]
    events = settings.get("hooks", {})
    if not isinstance(events, dict):
        yield None
        events = {}
    for event, groups in events.items():
        if not isinstance(groups, list):
            yield None
            continue
        for group in groups:
            nested = group.get("hooks", []) if isinstance(group, dict) else None
            if isinstance(group, dict) and "type" in group:
                nodes.append((event, group))
            if isinstance(nested, list):
                nodes += [(event, node) for node in nested]
            else:
                yield None
    for event, node in nodes:
        if not isinstance(node, dict):
            yield None
        elif "command" in node:
            args = node.get("args", [])
            texts = [node["command"], *(args if isinstance(args, list) else [None])]
            strings = tuple(text for text in texts if isinstance(text, str))
            if len(strings) < len(texts):
                yield None
            if isinstance(node["command"], str):
                # Exec form is an `args` list, also empty; None means shell form.
                is_exec = isinstance(node.get("args"), list)
                yield event, strings[0], strings[1:] if is_exec else None


def settings_commands(
        config: Path, project_dir: Path,
) -> tuple[list[tuple[str, str, str, tuple[str, ...] | None]], list[Finding]]:
    """(settings file, event, command, args) per registration, and unreadable files."""
    paths = [folder / name for folder in (config, project_dir / ".claude")
             for name in ("settings.json", "settings.local.json")]
    commands, findings, read = [], [], set()
    for path in paths:
        target = os.path.realpath(path)
        if target in read:
            continue
        try:
            found = list(_registrations(json.loads(read_limited(path).decode("utf-8"))))
        except FileNotFoundError:
            continue  # not read: another name may still reach the target
        except (OSError, ValueError, RecursionError):
            found = [None]
        read.add(target)
        if None in found:
            findings.append(_incomplete(f"cannot read {path}"))
        commands += [(str(path), *item) for item in found if item is not None]
    return commands, findings


# --- command candidates -----------------------------------------------------


def _split_words(text: str) -> list[str]:
    """Shell words of `text`, without its unquoted operators."""
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError:  # unbalanced quote
        return _UNBALANCED_SPLIT.split(text)
    return [token for token in tokens if not _OPERATOR.fullmatch(token)]


def _text_candidates(text: str, depth: int) -> set[str]:
    return set().union(*(_word_candidates(word, text, depth) for word in _split_words(text)))


def _word_candidates(word: str, source: str | None, depth: int) -> set[str]:
    """Candidates of one word of `source`; an args element has no source."""
    nested = set()
    if depth < MAX_NESTING and word != source and _MAYBE_SHELL.search(word):
        nested = _text_candidates(word, depth + 1)
    pieces = _PIECE_SPLIT.split(word)
    values = {word[match.end():] for match in re.finditer("=", word)}
    return ({word, *pieces} | values | nested) - {""}


def command_candidates(command: str) -> set[str]:
    """Every string in a shell command that may be a path or a program name."""
    return _text_candidates(command, 0)


def path_matches(pattern: str, path: str) -> bool:
    """True when `pattern` matches `path` or one of its ancestors, segment by segment."""
    wanted, actual = pattern.split("/"), path.split("/")
    return len(actual) >= len(wanted) and all(
        want == have or (not _OPERATOR.search(have) and fnmatchcase(have, want))
        for want, have in zip(wanted, actual))


def is_unclear(command: str, args: tuple[str, ...] | None) -> bool:
    """True when a text holds `..`, a wildcard or an expansion of an unknown variable."""
    return any(_UNCLEAR.search(_VARIABLE.sub("", text)) for text in (command, *(args or ())))


# --- disk -------------------------------------------------------------------


def _examine(path: str, segment: str, problems: list[str]) -> Iterator[str | None]:
    """One item per entry examined in `path`: the child when it matches, else None."""
    base = path.rstrip("/")
    problem = f"cannot read {path}"
    child = None
    try:
        os.lstat(f"{base}/{segment}")
        child = f"{base}/{segment}"
    except (FileNotFoundError, NotADirectoryError, UnicodeEncodeError):
        pass  # no such child; a name that cannot be encoded cannot exist
    except OSError:
        problems.append(problem)
    yield child
    if not re.search(r"[*?\[]", segment):
        return
    try:
        with os.scandir(path) as items:
            for item in items:
                is_hidden = item.name.startswith(".") and not segment.startswith(".")
                matches = not is_hidden and fnmatchcase(item.name, segment)
                yield f"{base}/{item.name}" if matches else None
    except (FileNotFoundError, NotADirectoryError):
        pass  # gone, or a file: no children
    except OSError:
        problems.append(problem)


def filesystem_survivors(
        pattern: str, shown: str | None = None,
) -> tuple[list[str], list[str]]:
    """Paths on disk that match an absolute pattern, and what stopped the search.

    A limit problem names `shown`, the pattern as the register writes it.
    """
    problems: list[str] = []
    frontier = ["/"]
    segments = [segment for segment in pattern.split("/") if segment]
    examined = 0
    for index, segment in enumerate(segments, start=1):
        is_last = index == len(segments)
        found: dict[str, None] = {}  # an ordered set
        for path in frontier:
            for child in _examine(path, segment, problems):
                examined += 1
                if examined > MAX_ENTRIES:
                    problems.append(f"search budget exhausted: {shown or pattern}")
                    return list(found) if is_last else [], problems
                if child is None or child in found:
                    continue
                if is_last and len(found) == MAX_MATCHES:
                    problems.append(
                        f"more than {MAX_MATCHES} matches: {shown or pattern}")
                    return list(found), problems
                found[child] = None
        frontier = list(found)
    return frontier, problems


# --- report -----------------------------------------------------------------


def resolved_registrations(
        commands: list[tuple[str, str, str, tuple[str, ...] | None]],
        dirs: dict[str, str],
) -> tuple[list[tuple[str, str, set[str]]], list[Finding]]:
    """(settings file, event, resolved candidates) per registration."""
    registrations, findings = [], []
    for file, event, command, args in commands:
        if any(len(text) > MAX_COMMAND for text in (command, *(args or ()))):
            findings.append(_incomplete(f"command too long in {file} ({event})"))
        if args is None:
            candidates = command_candidates(command[:MAX_COMMAND])
        else:
            candidates = set().union(*(_word_candidates(text[:MAX_COMMAND], None, 0)
                                       for text in (command, *args)))
        registrations.append((file, event, {_resolve(text, dirs) for text in candidates}))
    return registrations, findings


def _is_registered(pattern: str, candidates: set[str]) -> bool:
    if "/" in pattern:
        return any(path_matches(pattern, path) for path in candidates)
    return any(path_matches(pattern, path.rsplit("/", 1)[-1]) for path in candidates)


def _patterns(tombstone: Tombstone, dirs: dict[str, str]) -> list[tuple[str, str]]:
    """(artifact as the register writes it, resolved pattern) per artifact."""
    return [(raw, _resolve(raw, dirs)) for raw in tombstone.artifacts]


def _matching_hooks(
        patterns: list[tuple[str, str]], registrations: list[tuple[str, str, set[str]]],
) -> Iterator[tuple[str, str, str]]:
    """(settings file, event, first matching artifact) per matching registration."""
    for file, event, candidates in registrations:
        for raw, pattern in patterns:
            if _is_registered(pattern, candidates):
                yield file, event, raw
                break


def _disk_matches(patterns: list[tuple[str, str]]) -> tuple[list[str], list[str]]:
    """Sorted paths that match the path patterns, and the problems of the search."""
    paths, problems = set(), []
    for raw, pattern in patterns:
        if "/" in pattern:
            matches, stopped = filesystem_survivors(pattern, raw)
            paths.update(matches)
            problems += stopped
    return sorted(paths), problems


def _survivors(
        tombstone: Tombstone, age: int, registrations: list[tuple[str, str, set[str]]],
        dirs: dict[str, str],
) -> tuple[list[Finding], list[str]]:
    """Findings for one tombstone, and the problems of its disk search."""
    title = f"{tombstone.name}: dead since {tombstone.decided_on} ({age} days)"
    fix = f"remove it (successor: {tombstone.successor or 'none'})"
    patterns = _patterns(tombstone, dirs)
    # Never print the command: it can hold credentials.
    findings = [
        _finding("HIGH", f"{title}, still registered: {event} hook matches {raw}", fix, file)
        for file, event, raw in _matching_hooks(patterns, registrations)]
    paths, problems = _disk_matches(patterns)
    findings += [_finding("MEDIUM", f"{title}, still on disk", fix, path) for path in paths]
    return findings, problems


def _one_line(value: object) -> str:
    return " ".join(str(value).splitlines())


def _finding_line(finding: Finding) -> str:
    place = f" ({location(finding)})" if location(finding) else ""
    return _one_line(f"- [{finding.severity}] {finding.title}{place} — {finding.fix}")


def _render(findings: list[Finding], tracked: int) -> str:
    counts = Counter(finding.severity for finding in findings)
    severities = ", ".join(f"{counts[name]} {name.lower()}" for name in SEVERITIES)
    return "\n".join(["# Tombstones", "", *map(_finding_line, findings), "",
                      f"Summary: {severities}; {tracked} tracked", "", HOW_TO_PROCEED])


def run(register: Path, config: Path, project_dir: Path, today: date) -> str:
    """The whole report; raises RegisterError when the register cannot be used."""
    tombstones, others = load_register(register)
    if not tombstones and not others:
        return "no tombstones tracked"
    dirs = known_dirs(config, project_dir)
    commands, unreadable = settings_commands(config, project_dir)
    registrations, too_long = resolved_registrations(commands, dirs)
    survivors, problems = [], []
    for tombstone in tombstones:
        age = (today - tombstone.decided_on).days
        found, stopped = _survivors(tombstone, age, registrations, dirs)
        survivors += [(-age, severity_rank(item.severity), item.title, item) for item in found]
        problems += stopped
    others += unreadable + too_long + [_incomplete(text) for text in dict.fromkeys(problems)]
    findings = [row[-1] for row in sorted(survivors, key=lambda row: row[:-1])]
    findings += sorted(others, key=lambda item: (severity_rank(item.severity), item.title))
    if not findings:
        return f"tombstones: green, {len(tombstones)} tracked, no survivors"
    return _render(findings, len(tombstones))


# --- fix manifest -----------------------------------------------------------


def _action(action: str, target: object, source_finding: str) -> dict:
    return {"action": action, "target": target, "source_finding": source_finding}


def build_manifest(register: Path, config: Path, project_dir: Path, today: date) -> dict:
    """Each equal action once: removals, then moves by path; report problems go to stderr."""
    tombstones, others = load_register(register)
    # A manifest is applied later, maybe from another directory.
    config, project_dir = (Path(os.path.abspath(path)) for path in (config, project_dir))
    dirs = known_dirs(config, project_dir)
    commands, unreadable = settings_commands(config, project_dir)
    registrations, too_long = resolved_registrations(commands, dirs)
    removals, moves, stopped = [], [], []
    for tombstone in tombstones:
        dead = f"{tombstone.name}: dead since {tombstone.decided_on}"
        patterns = _patterns(tombstone, dirs)
        removals += [
            _action("remove-settings-entry", {"file": file, "event": event},
                    f"{dead}, remove each {event} hook that matches {raw}")
            for file, event, raw in _matching_hooks(patterns, registrations)]
        paths, problems = _disk_matches(patterns)
        moves += [_action("trash-path", path, dead) for path in paths]
        stopped += problems
    # An empty register gives a report without findings, whatever the settings hold.
    if tombstones or others:
        others += unreadable + too_long + [_incomplete(text) for text in stopped]
        for title in dict.fromkeys(finding.title for finding in others):
            print(f"audit-tombstones: {_one_line(title)}", file=sys.stderr)
    moves.sort(key=lambda move: move["target"])
    # A target is a dict for a removal, so the whole action is compared as JSON text.
    unique = {json.dumps(action): action for action in removals + moves}
    return {"version": 1, "actions": list(unique.values())}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--register", type=Path,
                        default=Path.home() / ".local/state/claude-checkup/tombstones.json")
    parser.add_argument("--config-dir", type=Path, help="default: the config dir")
    parser.add_argument("--project-dir", type=Path, help="default: the current directory")
    parser.add_argument("--manifest", action="store_true",
                        help="print a fix manifest (JSON) instead of the report")
    args = parser.parse_args(argv)

    # Names and paths may hold text that stdout cannot encode.
    sys.stdout.reconfigure(errors="backslashreplace")
    try:
        inputs = (args.register, args.config_dir or config_dir(),
                  args.project_dir or Path.cwd(), date.today())
        # json.dumps escapes all non-ASCII text, so each path arrives exact.
        print(json.dumps(build_manifest(*inputs), indent=2) if args.manifest else run(*inputs))
    except RegisterError as error:
        print(f"audit-tombstones: {_one_line(error)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
