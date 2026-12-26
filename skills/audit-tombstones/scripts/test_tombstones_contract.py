"""Tests for tombstones: whole-word candidates, exec form, settings links, raw titles."""

from __future__ import annotations

import json

import pytest

import tombstones
from test_tombstones import (GREEN, INCOMPLETE, _entry, _high, _hook, _lines,
                             _register, _report_for, _run, _settings, _touch, env)


def _exec(command: str, *args: str) -> dict:
    """An exec-form hook: the `args` key is present even when the list is empty."""
    return {"type": "command", "command": command, "args": list(args)}


# --- whole words ------------------------------------------------------------


@pytest.mark.parametrize("pattern, path, near", [
    pytest.param("/gone/Dropbox (Personal)/pidash.py",
                 "/gone/Dropbox (Personal)/pidash.py",
                 "/gone/Dropbox (Personal)/pidash.pyc", id="parentheses literal"),
    pytest.param("/g*/Dropbox (Personal)/pidash.py",
                 "/gone/Dropbox (Personal)/pidash.py",
                 "/gone/Dropbox (Work)/pidash.py", id="wildcard folder"),
    pytest.param("/gone/Dropbox (Personal)/*.py",
                 "/gone/Dropbox (Personal)/pidash.py",
                 "/gone/Dropbox (Personal)/pidash.sh", id="wildcard file"),
    pytest.param("/gone/Bob's Mac/pidash.py", "/gone/Bob's Mac/pidash.py",
                 "/gone/Bob's Mac/pidash.pyc", id="apostrophe"),
    pytest.param("/gone/Bob's Mac/pid*", "/gone/Bob's Mac/pidash.py",
                 "/gone/Bob's PC/pidash.py", id="apostrophe wildcard"),
])
@pytest.mark.parametrize("template", [
    'python3 "{}"', 'run --script="{}"',
])
def test_quoted_path_with_shell_characters_is_a_dangling_registration(
        env, template, pattern, path, near):
    settings = env.cfg / "settings.json"
    dead, live = _hook(template.format(path)), _hook(template.format(near))

    assert _lines(_report_for(env, pattern, live, dead)) == [_high(settings, pattern)]
    assert _report_for(env, pattern, live) == GREEN


@pytest.mark.parametrize("command, present", [
    ('python3 "/gone/Dropbox (Personal)/pidash.py"',
     {"python3", "/gone/Dropbox (Personal)/pidash.py"}),
    ("python3 \"/gone/Bob's Mac/pidash.py\"",
     {"python3", "/gone/Bob's Mac/pidash.py"}),
    ("run --dir=\"/o'k/a=b;c\" tail",
     {"run", "--dir=/o'k/a=b;c", "/o'k/a=b;c", "b;c", "tail"}),
])
def test_word_and_each_remainder_after_equals_stay_whole_candidates(command, present):
    candidates = tombstones.command_candidates(command)

    assert present <= candidates
    assert command not in candidates


def test_empty_command_has_no_non_empty_candidate():
    assert not any(tombstones.command_candidates(""))


@pytest.mark.parametrize("char", list("();<>|&"))
def test_wildcard_never_spans_an_operator_but_an_equal_segment_matches(char):
    path = f"/h/a{char}b/x.py"

    assert tombstones.path_matches(path, path) is True
    assert tombstones.path_matches("/h/*/x.py", path) is False
    assert tombstones.path_matches(f"/h/a{char}b/*.py", path) is True
    assert tombstones.path_matches("/h/*/x.py", "/h/a'b/x.py") is True


def test_disk_walk_wildcard_still_matches_names_that_hold_operators(env):
    hits = _touch(env.hooks, "pidash (1).py", "pidash;a&b")
    _touch(env.hooks, "live (1).py")

    matches, problems = tombstones.filesystem_survivors(f"{env.hooks}/pidash*")

    assert sorted(matches) == sorted(str(path) for path in hits)
    assert problems == []


# --- exec form --------------------------------------------------------------


@pytest.mark.parametrize("path, dead, near", [
    pytest.param("/gone/Bob's Mac/pidash.py",
                 _exec("python3", "/gone/Bob's Mac/pidash.py"),
                 _exec("python3", "/gone/Bob's Mac/pidash.pyc"), id="args apostrophe"),
    pytest.param("/gone/My Tools/pidash", _exec("/gone/My Tools/pidash", "x"),
                 _exec("/gone/My Tools/pidash-notify", "x"), id="command with space"),
    pytest.param("/gone/My Tools/pidash", _exec("/gone/My Tools/pidash"),
                 _hook("/gone/My Tools/pidash"), id="empty args"),
    pytest.param("/gone/a;b (c)/pidash", _exec("run", "-v", "/gone/a;b (c)/pidash"),
                 _exec("run", "-v", "/gone/a;b (d)/pidash"), id="args operators"),
    pytest.param("/gone/pidash.py", _exec("python3 /gone/pidash.py"),
                 _exec("python3 /gone/pidash.pyc"), id="nested parse of command"),
])
def test_exec_form_command_and_args_are_read_without_a_shell(env, path, dead, near):
    settings = env.cfg / "settings.json"

    assert _lines(_report_for(env, path, near, dead)) == [_high(settings, path)]
    assert _report_for(env, path, near) == GREEN


def test_shell_form_command_with_a_space_is_split_and_stays_green(env):
    path = "/gone/My Tools/pidash"

    assert _report_for(env, path, _hook(path)) == GREEN


def test_exec_form_status_line_reads_the_command_as_one_word(env):
    path = "/gone/My Tools/pidash"
    _register(env, _entry(path))
    settings = env.cfg / "settings.json"
    settings.write_text(json.dumps({"statusLine": _exec(path)}))

    assert _lines(_run(env)) == [_high(settings, path, event="statusLine")]


def test_settings_commands_keeps_args_apart_from_the_command(env):
    settings = env.cfg / "settings.json"
    settings.write_text(json.dumps({
        "statusLine": _exec("/a b/bar", "-n"),
        "hooks": {"Stop": [{"hooks": [_exec("/a b/one"), _hook("two x")]}],
                  "End": [_exec("three", "c d", "e")]}}))

    commands, findings = tombstones.settings_commands(env.cfg, env.project)

    assert sorted(commands, key=lambda row: row[2]) == [
        (str(settings), "statusLine", "/a b/bar", ("-n",)),
        (str(settings), "Stop", "/a b/one", ()),
        (str(settings), "End", "three", ("c d", "e")),
        (str(settings), "Stop", "two x", None)]
    assert findings == []


# --- settings files reached by two names ------------------------------------


def test_missing_first_name_does_not_hide_the_readable_settings_file(env):
    (env.cfg / "settings.json").symlink_to("missing/../settings.local.json")
    local = _settings(env.cfg / "settings.local.json", _hook("/gone/pidash"))
    _register(env, _entry("/gone/pidash"))

    commands, findings = tombstones.settings_commands(env.cfg, env.project)

    assert commands == [(str(local), "Stop", "/gone/pidash", None)]
    assert findings == []
    assert _lines(_run(env)) == [_high(local, "/gone/pidash")]


@pytest.mark.parametrize("target", [
    "settings.local.json", "missing/../settings.local.json",
])
def test_unreadable_settings_file_with_two_names_is_one_info(env, target):
    (env.cfg / "settings.json").symlink_to(target)
    (env.cfg / "settings.local.json").write_text("{broken")
    _register(env, _entry("/gone/pidash"))

    [line] = _lines(_run(env))

    assert line.startswith(f"{INCOMPLETE}cannot read {env.cfg / 'settings'}")


# --- limit titles -----------------------------------------------------------


@pytest.mark.parametrize("folder, pattern", [
    ("x", "~/x/*"), ("y", "${HOME}/y/pid*"),
])
@pytest.mark.parametrize("title, files, max_entries", [
    ("more than 100 matches", 101, None),
    ("search budget exhausted", 50, 10),
])
def test_limit_title_shows_the_pattern_as_written_in_the_register(
        env, monkeypatch, folder, pattern, title, files, max_entries):
    (env.home / folder).mkdir()
    _touch(env.home / folder, *[f"pidash{n}" for n in range(files)])
    if max_entries:
        monkeypatch.setattr(
            tombstones, "MAX_ENTRIES", len(env.home.parts) + max_entries)
    _register(env, _entry(pattern))

    [info] = [line for line in _lines(_run(env)) if line.startswith("- [INFO]")]

    assert info.startswith(f"{INCOMPLETE}{title}: {pattern}")
    assert str(env.home) not in info
