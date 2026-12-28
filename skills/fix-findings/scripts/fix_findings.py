#!/usr/bin/env python3
"""Parse a fix manifest and tell the narrowing actions from the widening ones."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

_LIB = Path(__file__).resolve().parents[3] / "lib"
if not _LIB.is_dir():
    sys.exit(f"claude-checkup: shared modules not found at {_LIB}")
if str(_LIB) not in sys.path:
    sys.path.insert(0, str(_LIB))

from frontmatter import DOCUMENT, typed_fields

NARROWING, WIDENING = "narrowing", "widening"
ACTIONS = ("trash-path", "remove-settings-entry", "add-permission",
           "enable-plugin", "grant-scope")
TRASH_FOLDERS = ("hooks", "skills")
TRASH_ROOT = "_checkup_trash"
JOURNAL = "checkup-undo-log.md"
SETTINGS_NAMES = ("settings.json", "settings.local.json")
MAX_LINKS = 40  # links followed for one path


class ManifestError(Exception):
    """The manifest is unusable: nothing in it is acted on."""


class Blocked(Exception):
    """An executed step failed: the run stops."""


@dataclass(frozen=True)
class Action:
    action: str
    target: object
    source_finding: str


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
    return f'"{destination}"' in line or f" -> {destination} | " in line
