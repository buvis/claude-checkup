"""Tests for fix_findings: the manifest parser and the narrowing/widening classifier."""

from __future__ import annotations

import copy
import dataclasses
import json
from uuid import uuid4

import pytest

from fix_findings import (ACTIONS, NARROWING, WIDENING, Action, Blocked,
                          ManifestError, classify, parse_manifest)

ALLOW_ENTRY = {"file": "/c/settings.json", "allow": "Bash(rm:*)"}


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    return folder


def _item(action="trash-path", target="/c/hooks/old.py", source="old.py is dead",
          **extra) -> dict:
    return {"action": action, "target": target, "source_finding": source, **extra}


def _without(key: str) -> dict:
    return {name: value for name, value in _item().items() if name != key}


def _manifest(*items, **extra) -> str:
    return json.dumps({"version": 1, "actions": list(items), **extra})


def _assert_rejected(text: str) -> None:
    with pytest.raises(ManifestError) as caught:
        parse_manifest(text)
    assert str(caught.value).strip()


# --- constants and types ----------------------------------------------------


def test_vocabulary_is_the_documented_one():
    assert (NARROWING, WIDENING) == ("narrowing", "widening")
    assert ACTIONS == ("trash-path", "remove-settings-entry", "add-permission",
                       "enable-plugin", "grant-scope")


def test_blocked_step_and_rejected_manifest_are_separate_errors():
    assert issubclass(Blocked, Exception) and issubclass(ManifestError, Exception)
    assert not issubclass(Blocked, ManifestError)
    assert not issubclass(ManifestError, Blocked)


def test_parsed_action_cannot_be_changed():
    [action] = parse_manifest(_manifest(_item()))

    with pytest.raises(dataclasses.FrozenInstanceError):
        action.target = "/c/hooks/other.py"
    assert action.target == "/c/hooks/old.py"


# --- parse_manifest: accepted -----------------------------------------------


def test_every_action_is_returned_with_its_fields_in_manifest_order():
    event = {"file": "/c/settings.local.json", "event": "Stop"}
    other = {"plugin": "warden"}

    assert parse_manifest(_manifest(
        _item("grant-scope", "repo", "scope is missing"),
        _item("trash-path", "/c/skills/z", "z is dead"),
        _item("remove-settings-entry", ALLOW_ENTRY, "rule is too broad"),
        _item("trash-path", "/c/hooks/a.py", "a is dead"),
        _item("remove-settings-entry", event, "hook is dangling"),
        _item("remove-settings-entry", other, "unknown shape"),
        _item("enable-plugin", "warden@buvis", "plugin is off"),
        _item("add-permission", "Bash(ls:*)", "rule is missing"),
    )) == [
        Action("grant-scope", "repo", "scope is missing"),
        Action("trash-path", "/c/skills/z", "z is dead"),
        Action("remove-settings-entry", ALLOW_ENTRY, "rule is too broad"),
        Action("trash-path", "/c/hooks/a.py", "a is dead"),
        Action("remove-settings-entry", event, "hook is dangling"),
        Action("remove-settings-entry", other, "unknown shape"),
        Action("enable-plugin", "warden@buvis", "plugin is off"),
        Action("add-permission", "Bash(ls:*)", "rule is missing"),
    ]


def test_long_manifest_is_returned_in_full_and_in_order():
    numbers = range(200)

    assert parse_manifest(_manifest(*[
        _item(target=f"/c/hooks/{number}.py", source=f"finding {number}")
        for number in numbers
    ])) == [
        Action("trash-path", f"/c/hooks/{number}.py", f"finding {number}")
        for number in numbers
    ]


def test_repeated_action_is_returned_each_time():
    expected = Action("trash-path", "/c/hooks/old.py", "old.py is dead")

    assert parse_manifest(_manifest(_item(), _item())) == [expected, expected]


@pytest.mark.parametrize("action", [
    "remove-settings-entry", "add-permission", "enable-plugin", "grant-scope",
])
@pytest.mark.parametrize("target", [
    "any text", "/c/hooks/a", {"name": "x"}, {"file": "/c/settings.json", "list": [1]},
])
def test_action_other_than_trash_accepts_a_string_or_an_object(action, target):
    assert parse_manifest(_manifest(_item(action, target))) == [
        Action(action, target, "old.py is dead")]


def test_empty_action_list_is_valid():
    assert parse_manifest(_manifest()) == []


@pytest.mark.parametrize("target", ["hooks/old.py", "~/hooks/old.py", "./skills/a"])
def test_trash_target_that_is_not_absolute_is_kept_as_written(target):
    assert parse_manifest(_manifest(_item(target=target))) == [
        Action("trash-path", target, "old.py is dead")]


@pytest.mark.parametrize("target", ["/c/skills/z/", "/c/a ", "/c//a/../b", "/"])
def test_absolute_trash_target_and_long_source_are_kept_as_written(target):
    source = "kůň→死" * 100
    assert len(source) == 500

    assert parse_manifest(_manifest(_item(target=target, source=source))) == [
        Action("trash-path", target, source)]


def test_unknown_keys_are_ignored():
    text = _manifest(_item(classification="widening", note=[1]), comment="x")

    assert parse_manifest(text) == [
        Action("trash-path", "/c/hooks/old.py", "old.py is dead")]


# --- parse_manifest: rejected -----------------------------------------------


@pytest.mark.parametrize("text", [
    pytest.param("", id="empty"),
    pytest.param("not json", id="words"),
    pytest.param(_manifest(_item())[:-1], id="truncated"),
    pytest.param(_manifest(_item()) + "}", id="trailing data"),
    pytest.param("[" * 100_000, id="deep list"),
    pytest.param('{"version": 1, "actions": ' + "[" * 100_000 + "]" * 100_000 + "}",
                 id="deep actions"),
    pytest.param('{"version": ' + "1" * 5_000 + ', "actions": []}', id="huge number"),
])
def test_unusable_json_is_a_manifest_error(text):
    _assert_rejected(text)


@pytest.mark.parametrize("top", [
    None, 1, "text", [], [{"version": 1, "actions": []}],
])
def test_top_level_that_is_not_an_object_is_rejected(top):
    _assert_rejected(json.dumps(top))


@pytest.mark.parametrize("version", [True, 1.0, "1", None, 0, 2, 11, [1]])
def test_version_other_than_the_integer_1_is_rejected(version):
    _assert_rejected(json.dumps({"version": version, "actions": [_item()]}))


def test_missing_version_is_rejected():
    _assert_rejected(json.dumps({"actions": [_item()]}))


@pytest.mark.parametrize("actions", [None, "", "trash-path", 0, {}, _item()])
def test_actions_that_are_not_a_list_are_rejected(actions):
    _assert_rejected(json.dumps({"version": 1, "actions": actions}))


def test_missing_actions_are_rejected():
    _assert_rejected(json.dumps({"version": 1}))


@pytest.mark.parametrize("item", [
    pytest.param(None, id="null item"),
    pytest.param("trash-path", id="string item"),
    pytest.param(["trash-path", "/c/hooks/a", "x"], id="list item"),
    pytest.param({}, id="empty item"),
    pytest.param(_without("action"), id="no action"),
    pytest.param(_without("target"), id="no target"),
    pytest.param(_without("source_finding"), id="no source"),
    pytest.param(_item(action="trash-paths"), id="longer action"),
    pytest.param(_item(action="trash"), id="shorter action"),
    pytest.param(_item(action="Trash-Path"), id="action case"),
    pytest.param(_item(action=""), id="empty action"),
    pytest.param(_item(action=None), id="null action"),
    pytest.param(_item(action=["trash-path"]), id="list action"),
    pytest.param(_item(action={"a": 1}), id="object action"),
    pytest.param(_item(source=""), id="empty source"),
    pytest.param(_item(source=None), id="null source"),
    pytest.param(_item(source=7), id="number source"),
    pytest.param(_item(source=["x"]), id="list source"),
    pytest.param(_item(target={"file": "/c/hooks/a"}), id="object trash target"),
])
@pytest.mark.parametrize("position", [0, 1, 2])
def test_one_invalid_action_rejects_the_whole_manifest(item, position):
    items = [_item(target="/c/hooks/a"), _item(target="/c/hooks/b")]
    assert len(parse_manifest(_manifest(*items))) == 2

    _assert_rejected(_manifest(*items[:position], item, *items[position:]))


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("target", ["", {}, None, [], ["/c/hooks/a"], 5, True])
def test_target_that_is_empty_or_of_another_type_is_rejected(action, target):
    _assert_rejected(_manifest(_item(action, target)))


# --- classify ---------------------------------------------------------------


@pytest.mark.parametrize("action, target", [
    ("trash-path", "/c/hooks/old.py"),
    ("trash-path", "/c/skills/gone"),
    ("remove-settings-entry", ALLOW_ENTRY),
    ("remove-settings-entry", {"allow": "WebFetch", "file": "/p/settings.local.json"}),
    ("remove-settings-entry", {**ALLOW_ENTRY, "allow": "Read"}),
    ("remove-settings-entry", {**ALLOW_ENTRY, "allow": "mcp__x__y"}),
])
def test_removing_a_file_or_an_allow_entry_narrows(action, target):
    assert classify(action, target) == NARROWING


def test_removing_any_allow_rule_of_any_file_narrows():
    target = {"file": f"/{uuid4().hex}/settings.json", "allow": f"Bash({uuid4().hex}:*)"}

    assert classify("remove-settings-entry", target) == NARROWING


@pytest.mark.parametrize("target", ["/c/hooks/old.py", ALLOW_ENTRY])
@pytest.mark.parametrize("action", [
    "add-permission", "enable-plugin", "grant-scope",
    "trash-paths", "trash", "Trash-Path", "remove-settings-entry ",
    "remove-settings", "narrowing", "",
    " trash-path", "trash-path\n", "TRASH-PATH",
])
def test_granting_or_unknown_action_widens_with_any_target(action, target):
    assert classify(action, target) == WIDENING


@pytest.mark.parametrize("target", ["/c/hooks/old.py", ALLOW_ENTRY])
def test_action_that_nobody_listed_widens(target):
    assert classify(f"x-{uuid4().hex}", target) == WIDENING


@pytest.mark.parametrize("target", [
    pytest.param({"file": "/c/settings.json", "event": "PreToolUse"}, id="PreToolUse"),
    pytest.param({"file": "/c/settings.json", "event": "Stop"}, id="Stop"),
    pytest.param({"file": "/c/settings.json", "event": "statusLine"}, id="status event"),
    pytest.param({"file": "/c/settings.json", "statusLine": "x"}, id="statusLine"),
    pytest.param({"file": "/c/settings.json", "deny": "Bash(rm:*)"}, id="deny"),
    pytest.param({"file": "/c/settings.json", "ask": "Bash(rm:*)"}, id="ask"),
    pytest.param({**ALLOW_ENTRY, "event": "Stop"}, id="allow and event"),
    pytest.param({**ALLOW_ENTRY, "deny": "Bash(rm:*)"}, id="allow and deny"),
    pytest.param({**ALLOW_ENTRY, "classification": "narrowing"}, id="extra key"),
    pytest.param({"allow": "Bash(rm:*)"}, id="no file"),
    pytest.param({"file": "/c/settings.json"}, id="no allow"),
    pytest.param({"file": "/c/settings.json", "Allow": "Bash(rm:*)"}, id="key case"),
    pytest.param({**ALLOW_ENTRY, "allow": ["Bash(rm:*)"]}, id="allow list"),
    pytest.param({**ALLOW_ENTRY, "allow": None}, id="allow null"),
    pytest.param({**ALLOW_ENTRY, "file": 1}, id="file number"),
    pytest.param({}, id="empty object"),
    pytest.param(["file", "allow"], id="list of the keys"),
    pytest.param("allow", id="string"),
    pytest.param(None, id="null"),
])
def test_any_other_settings_removal_widens(target):
    assert classify("remove-settings-entry", target) == WIDENING


@pytest.mark.parametrize("known", [ALLOW_ENTRY, {"file": "/c/settings.json"}])
def test_settings_removal_with_a_key_that_nobody_listed_widens(known):
    assert classify("remove-settings-entry", {**known, uuid4().hex: "x"}) == WIDENING


@pytest.mark.parametrize("action, target, expected", [
    ("add-permission", "Bash(ls:*)", WIDENING),
    ("enable-plugin", "warden", WIDENING),
    ("grant-scope", "repo", WIDENING),
    ("remove-settings-entry", {"file": "/c/settings.json", "event": "Stop"}, WIDENING),
    ("remove-settings-entry", {"file": "/c/settings.json", "deny": "Read"}, WIDENING),
    ("remove-settings-entry", ALLOW_ENTRY, NARROWING),
    ("trash-path", "/c/hooks/old.py", NARROWING),
])
@pytest.mark.parametrize("claim", [NARROWING, WIDENING])
def test_classification_in_the_manifest_has_no_effect(action, target, expected, claim):
    text = _manifest(_item(action, target, classification=claim), classification=claim)

    [parsed] = parse_manifest(text)

    assert classify(parsed.action, parsed.target) == expected


def test_classify_ignores_the_disk_and_leaves_its_input_unchanged(home):
    present = home / "old.py"
    present.write_text("x = 1\n")
    target = copy.deepcopy(ALLOW_ENTRY)

    assert classify("trash-path", str(present)) == NARROWING
    assert classify("trash-path", str(home / "gone.py")) == NARROWING
    assert classify("remove-settings-entry", target) == NARROWING
    assert target == ALLOW_ENTRY
    assert present.read_text() == "x = 1\n"
