#!/usr/bin/env python3
"""Parse a fix manifest and tell the narrowing actions from the widening ones."""

from __future__ import annotations

import json
from dataclasses import dataclass

NARROWING, WIDENING = "narrowing", "widening"
ACTIONS = ("trash-path", "remove-settings-entry", "add-permission",
           "enable-plugin", "grant-scope")


class ManifestError(Exception):
    """The manifest is unusable: nothing in it is acted on."""


class Blocked(Exception):
    """An executed step failed: the run stops."""


@dataclass(frozen=True)
class Action:
    """One action of the manifest, as written."""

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
