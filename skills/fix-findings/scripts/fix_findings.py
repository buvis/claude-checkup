#!/usr/bin/env python3
"""Plan or apply the clear moves of a fix manifest, the rest is by hand; or undo one run."""

from __future__ import annotations

import argparse
import fcntl
import itertools
import json
import os
import re
import stat
import sys
from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from fnmatch import fnmatchcase
from pathlib import Path

_SKILLS = Path(__file__).resolve().parents[2]
for _entry in (_SKILLS.parent / "lib", _SKILLS / "audit-tombstones" / "scripts"):
    if not _entry.is_dir():
        sys.exit(f"claude-checkup: shared modules not found at {_entry}")
    if str(_entry) not in sys.path:
        sys.path.insert(0, str(_entry))

from claude_paths import config_dir
from frontmatter import DOCUMENT, typed_fields
from tombstones import (MAX_BYTES, is_unclear, known_dirs, read_limited,
                        resolved_registrations, settings_commands)

NARROWING, WIDENING = "narrowing", "widening"
ACTIONS = ("trash-path", "remove-settings-entry", "add-permission",
           "enable-plugin", "grant-scope")
TRASH_FOLDERS = ("hooks", "skills")
TRASH_ROOT = "_checkup_trash"
JOURNAL = "checkup-undo-log.md"
# No link is followed, and a pipe does not block.
JOURNAL_FLAGS = os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
# An undo only reads the journal, and never makes one.
UNDO_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
RUN_ID_FORM = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z"
SETTINGS_NAMES = ("settings.json", "settings.local.json")
MAX_ENTRIES = 5000  # directory entries examined in one search
MAX_LINKS = 40  # links followed for one path
MAX_LISTED = 10  # files that one reason lists
SEARCH_FOLDERS = ("hooks", "agents", "commands")
# Logs and tool caches name everything and load nothing.
SEARCH_SKIP = ("__pycache__", ".*_cache", "*.log", "*-cache.json")
FOLDER_COMMANDS = ("cd", "pushd", "popd", "chdir")
FOLDER_OPTIONS = ("-C", "--chdir", "--directory", "--cwd")
NOTHING = "nothing to do"
NOT_CHECKED = (
    "not checked: other projects and other .claude folders, managed settings, plugins, "
    "MCP servers, scripts outside the hooks folders, other files of a skill, instruction "
    "files, built-in items of the same name, logs and caches, files that a script loads "
    "without naming them")


class ManifestError(Exception):
    """The manifest is unusable: nothing in it is acted on."""


class Blocked(Exception):
    """An executed step failed; args: the reason, the journal line that can be missing or None."""


class _CannotSearch(Exception):
    """A path that can need the target cannot be searched; the text names the path."""


@dataclass(frozen=True)
class Action:
    action: str
    target: object
    source_finding: str


@dataclass(frozen=True)
class _Run:
    """What stays the same for every action of one run."""

    actions: list[Action]
    config: Path
    project_dir: Path
    run_id: str
    journal: int | None = None  # the open and locked journal of an apply or an undo
    writes: bool = True  # an undo adds nothing to the journal


@dataclass(frozen=True)
class _Entry:
    """One path of the search set; `name` is the name that it loads under."""

    path: str
    name: str
    kind: str  # "file", "definition", "settings", or "link" (only its trail counts)


# --- manifest ---------------------------------------------------------------


def parse_manifest(text: str) -> list[Action]:
    """Return the actions in manifest order; one invalid action rejects them all."""
    try:
        manifest = json.loads(text)
    except (ValueError, RecursionError) as error:
        raise ManifestError("the manifest is not valid JSON") from error
    if not isinstance(manifest, dict):
        raise ManifestError("the manifest is not a JSON object")
    version = manifest.get("version")
    # `True` and `1.0` equal 1, so the type is checked too.
    if type(version) is not int or version != 1:
        raise ManifestError("`version` must be the integer 1")
    items = manifest.get("actions")
    if not isinstance(items, list):
        raise ManifestError("`actions` must be a list")
    return [_parse_action(item, number) for number, item in enumerate(items, 1)]


def _parse_action(item: object, number: int) -> Action:
    """Return one checked action; an error names its position, never its content."""
    if not isinstance(item, dict):
        raise ManifestError(f"action {number} is not a JSON object")
    action = item.get("action")
    if action not in ACTIONS:
        raise ManifestError(
            f"action {number}: `action` must be one of {', '.join(ACTIONS)}")
    target = item.get("target")
    if not isinstance(target, (str, dict)) or not target:
        raise ManifestError(
            f"action {number}: `target` must be a non-empty string or object")
    if action == "trash-path" and not isinstance(target, str):
        raise ManifestError(f"action {number}: the target of trash-path must be a string")
    source = item.get("source_finding")
    if not isinstance(source, str) or not source:
        raise ManifestError(
            f"action {number}: `source_finding` must be a non-empty string")
    return Action(action, target, source)


# --- classification ---------------------------------------------------------


def classify(action: str, target: object) -> str:
    """Return NARROWING for the listed forms only; everything else is WIDENING."""
    if action == "trash-path":
        return NARROWING
    if (action == "remove-settings-entry" and isinstance(target, dict)
            and set(target) == {"file", "allow"}
            and all(isinstance(value, str) for value in target.values())):
        return NARROWING
    return WIDENING


# --- paths ------------------------------------------------------------------


def is_present(path: str) -> bool:
    """Tell whether a path exists; a link counts, and an unclear case is raised."""
    try:
        os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def trail(path: str) -> list[str]:
    """Return every path that opening an absolute path goes through, the real path last."""
    steps: list[str] = []
    here, links = "/", 0
    pending = path.split("/")[::-1]
    while pending:
        segment = pending.pop()
        if segment in ("", "."):
            continue
        if segment == "..":
            here = os.path.dirname(here)
            continue
        step = os.path.join(here, segment)
        steps.append(step)
        # `is_present` raises the errors that `islink` hides.
        if not (is_present(step) and os.path.islink(step)):
            here = step
            continue
        links += 1
        if links > MAX_LINKS:
            raise OSError(f"more than {MAX_LINKS} links in one path")
        target = os.readlink(step)
        if target.startswith("/"):
            here = "/"
        pending.extend(target.split("/")[::-1])
    # A path that ends in `.` or `..` ends at a folder that is not the last step.
    return steps if steps[-1:] == [here] else [*steps, here]


def settings_lead_inside(config: Path, project_dir: Path) -> bool:
    """Tell whether an active settings file leads into a place that this tool changes."""
    try:
        changed = [trail(str(config / name))[-1].casefold()
                   for name in (*TRASH_FOLDERS, TRASH_ROOT, JOURNAL)]
        steps = [step.casefold()
                 for folder in (config, project_dir / ".claude")
                 for name in SETTINGS_NAMES
                 for step in trail(str(folder / name))]
    except OSError:
        return True
    return any(step == place or step.startswith(f"{place}/")
               for step in steps for place in changed)


# --- frontmatter ------------------------------------------------------------


def definition_keys(text: str) -> dict | None:
    """Return the readable frontmatter keys; None means hooks, or that nobody knows."""
    text = text.replace("\r\n", "\n")
    if not text.lstrip("\ufeff").lstrip().startswith("---"):
        return {}
    keys, unread = typed_fields(text)
    if not keys or "hooks" in keys or {"hooks", "name", DOCUMENT} & set(unread):
        return None
    return keys


# --- journal ----------------------------------------------------------------


def trash_path(config: Path, run_id: str, source: str) -> str:
    """Return the place of `<config>/<folder>/<name>` below the day of the run."""
    folder, name = source.split("/")[-2:]
    return f"{config}/{TRASH_ROOT}/{run_id[:10]}/{folder}/{name}"


def journal_line(run_id: str, source: str, destination: str) -> str:
    """Return the `trash` line of conventions.md, with its undo command."""
    return (f'- {run_id} | trash | "{source}" -> "{destination}" | '
            f'undo: test ! -e "{source}" && mkdir -p "{os.path.dirname(source)}" && '
            f'mv -n "{destination}" "{source}"')


def names_trash_path(line: str, destination: str) -> bool:
    """Tell whether a tool line or a hand-written line names exactly this destination."""
    quoted, arrow = '"', " -> "
    # The part below the config dir names it too, after any spelling of that dir.
    if destination.startswith(f"/{TRASH_ROOT}/"):
        quoted, arrow = "", ""
    return f'{quoted}{destination}"' in line or f"{arrow}{destination} | " in line


def _journal_data(this: _Run) -> bytes:
    """Return the journal, of the open file when there is one; an absent one is empty."""
    if this.journal is None:
        path = this.config / JOURNAL
        return read_limited(path) if is_present(str(path)) else b""
    with open(this.journal, "rb", closefd=False) as file:
        file.seek(0)
        return file.read(MAX_BYTES + 1)


def _journal_problem(this: _Run) -> str | None:
    """Tell why the journal cannot take, and give back, the lines of all moves."""
    journal = f"{this.config}/{JOURNAL}"
    data = b""
    try:
        if this.journal is not None or is_present(journal):
            state = os.lstat(journal) if this.journal is None else os.fstat(this.journal)
            # An open journal that was replaced or deleted has no name left.
            if not stat.S_ISREG(state.st_mode) or state.st_nlink != 1:
                return f"the journal is not a plain file with one name: {json.dumps(journal)}"
            data = _journal_data(this)
    except OSError as error:
        return f"cannot read the journal: {_error_text(error)}"
    size = len(data) + (1 if this.writes and data and not data.endswith(b"\n") else 0)
    for action in this.actions:
        if action.action == "trash-path" and _has_form(action.target, this.config):
            destination = trash_path(this.config, this.run_id, action.target)
            size += len(journal_line(this.run_id, action.target, destination).encode()) + 1
    if size > MAX_BYTES:
        problem = ("has no room for this run" if this.writes
                   else "is too large, use its `undo:` commands by hand")
        return f"the journal {problem}: {json.dumps(journal)}"
    return None


def _lock_journal(this: _Run) -> str | None:
    """Lock the open journal, then check it again: another run can have changed it."""
    try:
        fcntl.flock(this.journal, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        return f"cannot lock the journal, another run can hold it: {_error_text(error)}"
    return _journal_problem(this)


def _append_line(journal: int, line: str) -> None:
    """Store one whole line on disk; it never joins an old line without a newline."""
    size = os.fstat(journal).st_size
    gap = "\n" if size and os.pread(journal, 1, size - 1) != b"\n" else ""
    data = f"{gap}{line}\n".encode("utf-8")
    try:
        while data:
            data = data[os.write(journal, data):]
    except OSError as error:
        try:
            os.ftruncate(journal, size)  # take the part of the line back
        except OSError:
            raise OSError(error.errno, f"{error.strerror}; a fragment of the line "
                          "can be in the journal") from error
        raise
    os.fsync(journal)


# --- checks 1 to 3: the target and its trash path ---------------------------


def _is_unsafe(text: str) -> bool:
    """Tell whether a path cannot stand in a journal line and its undo command."""
    return not text.isprintable() or any(char in text for char in '|"$>`\\')


def _has_form(target: str, config: Path) -> bool:
    """Tell whether a target is written exactly as `<config>/<folder>/<name>`."""
    parent, _, name = target.rpartition("/")
    return (parent in [f"{config}/{folder}" for folder in TRASH_FOLDERS]
            and name.isascii() and name not in ("", ".", ".."))


def _kind(path: str) -> int | None:
    """Return the file type of a path, not of what it links to; None when absent."""
    return stat.S_IFMT(os.lstat(path).st_mode) if is_present(path) else None


def _check_place(target: str, config: Path) -> str | None:
    if _is_unsafe(target):
        return "unsafe character in the path"
    if not _has_form(target, config) or _kind(os.path.dirname(target)) != stat.S_IFDIR:
        return "not a hook file in hooks/ or a skill in skills/"
    return None


def _check_kind(target: str) -> str | None:
    parent, name = os.path.split(target)
    if os.path.basename(parent) == "hooks":
        return None if os.path.isfile(target) else "not a plain hook file"
    definition = f"{target}/SKILL.md"
    # With `.claude-plugin`, the folder loads as a plugin with its own hooks.
    if (not os.path.isdir(target) or _kind(definition) != stat.S_IFREG
            or is_present(f"{target}/.claude-plugin")):
        return "not a plain skill folder"
    keys = definition_keys(read_limited(Path(definition)).decode("utf-8", "ignore"))
    if not keys or keys.get("name", name) != name:
        return "not a plain skill: its frontmatter has hooks, another name or no readable keys"
    return None


def _check_trash(target: str, this: _Run) -> str | None:
    """One trash path has one journal line, ever."""
    destination = trash_path(this.config, this.run_id, target)
    lines = _journal_data(this).decode("utf-8", "ignore")
    below = destination[len(str(this.config)):].casefold()  # the journal is in the config dir
    if is_present(destination) or names_trash_path(lines.casefold(), below):
        return f"the trash path is taken or was used before: {destination}"
    for folder in list(Path(destination).parents)[:3]:
        if _kind(str(folder)) not in (None, stat.S_IFDIR):
            return f"the trash path leads through something that is no real folder: {folder}"
    return None


# --- checks 4 to 7: settings files and live commands ------------------------


def _check_settings(this: _Run, real: str) -> str | None:
    """Check the settings files, then each live command; `real` is the target path."""
    commands, findings = settings_commands(this.config, this.project_dir)
    if findings:
        return f"a settings file cannot be read whole: {findings[0].title.partition(': ')[2]}"
    active = [str(folder / name) for folder in (this.config, this.project_dir / ".claude")
              for name in SETTINGS_NAMES]
    for action in this.actions:
        if isinstance(action.target, dict) and action.target.get("file", active[0]) not in active:
            file = action.target["file"]
            shown = file if isinstance(file, str) else "a file that is not named by a text"
            return f"run this from the project of {shown}"
    dirs = known_dirs(this.config, this.project_dir)
    live = []
    for command in commands:
        file, event, text, args = command
        [(_, _, candidates)], too_long = resolved_registrations([command], dirs)
        if too_long or is_unclear(text, args) or _hides_folder(candidates, this.project_dir):
            return f"cannot tell what a command runs: {file} ({event})"
        live.append((file, event, candidates))
    for file, event, candidates in live:
        if any(_reaches(candidate, real, this.project_dir) for candidate in candidates):
            return f"a command needs it: {file} ({event})"
    return None


def _hides_folder(candidates: set[str], project_dir: Path) -> bool:
    """Tell whether a command can run in a folder that is not the project."""
    return any(
        candidate in FOLDER_COMMANDS or candidate.startswith(FOLDER_OPTIONS)
        or ("/" in candidate and not candidate.startswith("/")
            and not is_present(f"{project_dir}/{candidate}"))
        for candidate in candidates)


def _reaches(candidate: str, real: str, project_dir: Path) -> bool:
    """Tell whether a candidate names the target, its folder, or a path to one of them."""
    folder, name = real.casefold().split("/")[-2:]
    text = candidate.casefold()
    if Path(name).stem in text or text.rsplit("/", 1)[-1] == folder:
        return True
    # Hooks run in the project folder; `join` keeps an absolute candidate as it is.
    steps = [step.casefold() for step in trail(os.path.join(project_dir, candidate))]
    return real.casefold() in steps or real.casefold().startswith(f"{steps[-1].rstrip('/')}/")


# --- check 8: other files ---------------------------------------------------


def _children(folder: str, left_out: list[str], count: Iterator[int]) -> list[os.DirEntry]:
    """Return the entries of a folder that can load something; all of them count."""
    children = []
    with os.scandir(folder) as items:
        for item in items:
            if next(count) > MAX_ENTRIES:
                raise _CannotSearch(f"{folder}: more than {MAX_ENTRIES} entries in all")
            if item.path not in left_out and not any(
                    fnmatchcase(item.name, pattern) for pattern in SEARCH_SKIP):
                children.append(item)
    return sorted(children, key=lambda item: item.name)


def _search_set(this: _Run, left_out: list[str]) -> Iterator[_Entry]:
    """Yield each file that can name the target, and each link directly in `skills`."""
    count = itertools.count(1)
    # One real folder is searched once, under the name of the config dir.
    roots = {trail(str(folder))[-1]: str(folder)
             for folder in (this.project_dir / ".claude", this.config)}
    for root in roots.values():
        pending = [f"{root}/{name}" for name in SEARCH_FOLDERS if is_present(f"{root}/{name}")]
        while pending:
            folder = pending.pop()
            for item in _children(folder, left_out, count):
                if item.is_dir(follow_symlinks=False):
                    pending.append(item.path)
                    continue
                is_definition = (item.name.casefold().endswith(".md")
                                 and not folder.startswith(f"{root}/hooks"))
                yield _Entry(item.path, item.name, "definition" if is_definition else "file")
        skills = f"{root}/skills"
        for item in _children(skills, left_out, count) if is_present(skills) else ():
            if item.is_symlink():
                yield _Entry(item.path, item.name, "link")
            if is_present(f"{item.path}/SKILL.md"):
                yield _Entry(f"{item.path}/SKILL.md", item.name, "definition")
        for name in SETTINGS_NAMES:
            if is_present(f"{root}/{name}"):
                yield _Entry(f"{root}/{name}", name, "settings")


def _searched_text(entry: _Entry) -> str:
    """Return the text of a file, read through its links, for a search for a name."""
    try:
        text = read_limited(Path(entry.path)).decode("utf-8", "ignore")
    except OSError as error:
        # `read_limited` gives no errno for a file that is not regular or too large.
        if error.errno and not isinstance(error, (FileNotFoundError, NotADirectoryError)):
            raise
        raise _CannotSearch(entry.path) from error
    if entry.kind == "definition" and definition_keys(text) is None:
        raise _CannotSearch(f"{entry.path}: its frontmatter has hooks or is not readable")
    if entry.kind == "settings":
        # The second text has no escaped names.
        text += json.dumps(json.loads(text), ensure_ascii=False)
    return text


def _check_files(this: _Run, real: str, left_out: list[str]) -> str | None:
    stem = Path(real).stem.casefold()
    needed_by = []
    for entry in _search_set(this, left_out):
        if (real.casefold() in [step.casefold() for step in trail(entry.path)]
                or (entry.kind != "link"
                    and (Path(entry.name).stem.casefold() == stem
                         or stem in _searched_text(entry).casefold()))):
            needed_by.append(entry.path)
    if not needed_by:
        return None
    more = f" ({len(needed_by)} files in all)" if len(needed_by) > MAX_LISTED else ""
    return f"other files need it: {', '.join(needed_by[:MAX_LISTED])}{more}"


# --- run --------------------------------------------------------------------


def _error_text(error: Exception) -> str:
    """Return the class and the system text only: the message can hold a command."""
    strerror = getattr(error, "strerror", None)
    return type(error).__name__ + (f": {strerror}" if strerror else "")


def _decide(action: Action, this: _Run, moved: list[str]) -> str | None:
    """Return None for a clear move, NOTHING, or the reason why it is by hand."""
    if classify(action.action, action.target) == WIDENING:
        return "not a narrowing action"
    if action.action != "trash-path":
        return "settings files are edited by hand"
    target = action.target
    try:
        problem = _check_place(target, this.config)
        if problem:
            return problem
        if target.casefold() in [path.casefold() for path in moved] or not is_present(target):
            return NOTHING
        real = "/".join([trail(str(this.config))[-1], *target.split("/")[-2:]])
        return (_check_kind(target) or _check_trash(target, this)
                or _check_settings(this, real) or _check_files(this, real, [target, *moved]))
    except _CannotSearch as error:
        return f"cannot search {error}"
    except (OSError, ValueError, RecursionError) as error:
        return f"a check failed: {_error_text(error)}"


def _shown(target: object) -> str:
    """Return a target for the output; an object shows only the fields known to be safe."""
    if not isinstance(target, dict):
        return json.dumps(target)
    known = {key: target[key] for key in ("file", "event", "allow")
             if isinstance(target.get(key), str)}
    return json.dumps(known) + (", other fields not shown" if len(known) < len(target) else "")


def _stop(problem: str, code: int) -> int:
    print(f"error: {problem}", file=sys.stderr)
    return code


def _move(source: str, this: _Run) -> None:
    """Move one target to its trash path, then store its journal line."""
    destination = trash_path(this.config, this.run_id, source)
    try:
        # The trash root, the day, the folder: `mode` counts for the leaf only, so one by one.
        for folder in list(Path(destination).parents)[2::-1]:
            os.makedirs(folder, 0o700, exist_ok=True)
        os.rename(source, destination)
    except OSError as error:
        raise Blocked(_error_text(error), None) from error
    line = journal_line(this.run_id, source, destination)
    try:
        arrived = is_present(destination)
        done = arrived and not is_present(source)
    except OSError as error:
        raise Blocked(_error_text(error), line) from error
    if not done:
        raise Blocked("after the move, the target is still there or not in the trash",
                      line if arrived else None)
    try:
        _append_line(this.journal, line)
    except OSError as error:
        raise Blocked(_error_text(error), line) from error


def _report_blocked(blocked: Blocked, action: Action, later: list[Action]) -> None:
    """Report the failed step, its journal line if that can be missing, and what did not run."""
    reason, line = blocked.args
    _stop(f"blocked at {action.action} {_shown(action.target)}: {json.dumps(reason)}", 1)
    if line:
        # Raw, because a person copies it; check 1 made it safe.
        print("this journal line can be missing, add it if it is not there:", line, sep="\n")
    if later:
        print("not run:", *(f"- {item.action} {_shown(item.target)}" for item in later), sep="\n")


def _run_actions(this: _Run) -> int:
    """Decide and report each action in manifest order; an open journal means: do it too."""
    execute = this.journal is not None
    if execute:
        print(f"run id: {this.run_id}")
    moved, by_hand, nothing, code = [], [], 0, 0
    for number, action in enumerate(this.actions, 1):
        shown = _shown(action.target)
        print(f"{classify(action.action, action.target)} {action.action} {shown} "
              f"({json.dumps(action.source_finding)})")
        reason = _decide(action, this, moved)
        if reason is None:
            try:
                if execute:
                    _move(action.target, this)
            except Blocked as blocked:
                _report_blocked(blocked, action, this.actions[number:])
                code = 1
                break
            moved.append(action.target)
        elif reason == NOTHING:
            nothing += 1
        else:
            by_hand.append(f"- {action.action} {shown}: {json.dumps(reason)}")
    if by_hand:
        print("apply by hand:", *by_hand, sep="\n")
    print(NOT_CHECKED)
    print(f"{'applied' if execute else 'would apply'} {len(moved)}, "
          f"nothing to do {nothing}, by hand {len(by_hand)}")
    return code


def run(actions: list[Action], config: Path, project_dir: Path, now: datetime,
        execute: bool) -> int:
    """Check the settings and the journal, then run the actions; return the exit code."""
    run_id = now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    this = _Run(actions, config, project_dir, run_id)
    if settings_lead_inside(config, project_dir):
        return _stop("a settings file leads into a folder that this tool changes", 1)
    problem = _journal_problem(this)
    if problem:
        return _stop(problem, 1)
    if not execute:
        return _run_actions(this)
    try:
        journal = os.open(f"{config}/{JOURNAL}", JOURNAL_FLAGS, 0o600)
    except OSError as error:
        return _stop(f"cannot open the journal: {_error_text(error)}", 1)
    try:
        this = replace(this, journal=journal)
        problem = _lock_journal(this)
        return _stop(problem, 1) if problem else _run_actions(this)
    finally:
        os.close(journal)


# --- undo -------------------------------------------------------------------


def _source_of(line: str, this: _Run) -> str | None:
    """Return the source of a line that is exactly what an apply writes, else None."""
    source = line.partition(' | trash | "')[2].partition('" -> "')[0]
    if _is_unsafe(source) or not _has_form(source, this.config):
        return None
    destination = trash_path(this.config, this.run_id, source)
    return source if line == journal_line(this.run_id, source, destination) else None


def _restore(source: str, number: int, lines: list[str], this: _Run) -> str | None:
    """Move one item back: None when restored, else NOTHING or the reason."""
    destination = trash_path(this.config, this.run_id, source)
    present, trashed = is_present(source), is_present(destination)
    if present and not trashed:
        return NOTHING
    if present == trashed:
        state = "present" if present else "absent"
        return f"both the source and the trash path are {state}"
    below = destination[len(str(this.config)):].casefold()
    for other_number, other in enumerate(lines):
        if other_number != number and names_trash_path(other.casefold(), below):
            return f"another line names this trash path: {other}"
    for folder in list(Path(destination).parents)[:3]:
        if _kind(str(folder)) != stat.S_IFDIR:
            return f"the trash path leads through something that is no real folder: {folder}"
    parent = os.path.dirname(source)
    if _kind(parent) not in (None, stat.S_IFDIR):
        return f"the source leads through something that is no real folder: {parent}"
    os.makedirs(parent, exist_ok=True)
    os.rename(destination, source)
    if not is_present(source) or is_present(destination):
        return "after the move, the source is not there or the trash still holds it"
    return None


def _undo_lines(this: _Run) -> int:
    """Restore and report each journal line of the run, the last one first."""
    # Only `\n` ends a line; bytes that are not UTF-8 stay apart from each tool line.
    lines = _journal_data(this).decode("utf-8", "surrogateescape").split("\n")
    own = [number for number, line in enumerate(lines) if line.startswith(f"- {this.run_id} | ")]
    if not own:
        return _stop("the journal has no line of this run", 1)
    restored, nothing, failed = 0, 0, 0
    for number in reversed(own):
        source = _source_of(lines[number], this)
        if source is None:
            print(f"not restored, not a line of this tool: {json.dumps(lines[number])}")
            failed += 1
            continue
        try:
            reason = _restore(source, number, lines, this)
        except OSError as error:
            reason = _error_text(error)
        if reason is None:
            print(f"restored {json.dumps(source)}")
            restored += 1
        elif reason == NOTHING:
            print(f"{NOTHING} {json.dumps(source)}: "
                  "the source is present and the trash holds nothing")
            nothing += 1
        else:
            print(f"not restored {json.dumps(source)}: {json.dumps(reason)}")
            failed += 1
    print(f"restored {restored}, nothing to do {nothing}, not restored {failed}")
    return 1 if failed else 0


def undo(run_id: str, config: Path, project_dir: Path) -> int:
    """Check the run id, the settings and the journal, then move the items of one run back."""
    if not re.fullmatch(RUN_ID_FORM, run_id, re.ASCII):
        return _stop(f"not a run id: {json.dumps(run_id)}", 2)
    if settings_lead_inside(config, project_dir):
        return _stop("a settings file leads into a folder that this tool changes", 1)
    try:
        journal = os.open(f"{config}/{JOURNAL}", UNDO_FLAGS)
    except OSError as error:
        return _stop(f"cannot open the journal: {_error_text(error)}", 1)
    try:
        this = _Run([], config, project_dir, run_id, journal, writes=False)
        problem = _lock_journal(this)
        return _stop(problem, 1) if problem else _undo_lines(this)
    finally:
        os.close(journal)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", type=Path, metavar="MANIFEST",
                      help="show what would be done; nothing on disk changes")
    mode.add_argument("--apply", type=Path, metavar="MANIFEST",
                      help="move the clear targets to the trash folder and log each move")
    mode.add_argument("--undo", metavar="RUN_ID", help="move the items of one run back")
    parser.add_argument("--config-dir", type=Path, default=config_dir(),
                        help="Claude config dir (default: %(default)s)")
    parser.add_argument("--project-dir", type=Path, default=Path(),
                        help="project folder (default: the current folder)")
    options = parser.parse_args(argv)
    folders = (options.config_dir, options.project_dir)
    # Behind a link, `..` is another folder than `abspath` gives.
    if any(".." in folder.parts for folder in folders):
        return _stop("the config dir and the project dir must not hold a `..` segment", 2)
    config, project_dir = (Path(os.path.abspath(folder)) for folder in folders)
    if _is_unsafe(str(config)):
        return _stop(f"unsafe character in the config dir: {json.dumps(str(config))}", 2)
    if not os.path.isdir(config):
        return _stop(f"no config dir at {json.dumps(str(config))}", 2)
    if not os.path.isdir(project_dir):
        return _stop(f"no project dir at {json.dumps(str(project_dir))}", 2)
    if options.undo is not None:
        return undo(options.undo, config, project_dir)
    try:
        actions = parse_manifest(read_limited(options.apply or options.plan).decode("utf-8"))
    except ManifestError as error:
        return _stop(str(error), 2)
    except (OSError, ValueError) as error:
        return _stop(f"cannot read the manifest: {_error_text(error)}", 2)
    return run(actions, config, project_dir, datetime.now(timezone.utc),
               execute=options.apply is not None)


if __name__ == "__main__":
    sys.exit(main())
