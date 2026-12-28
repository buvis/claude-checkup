"""Tests for audit_context: the sources of the model that sets the context window."""

import json
import os
import re
import signal
import sys
from contextlib import contextmanager
from pathlib import Path

import audit_context
import pytest
from test_audit_context import (
    _LARGE,
    _MCP_TOOLS,
    _SMALL,
    _assert_window,
    _env,
    _run_main,
    _write_settings,
)


@pytest.mark.parametrize("user", [None, {"model": _LARGE}, _env(_LARGE)])
def test_environment_variable_decides_without_a_project_dir(tmp_path, monkeypatch, user):
    config, _, _ = _write_settings(tmp_path, None, None, user)
    monkeypatch.setenv("ANTHROPIC_MODEL", _SMALL)

    _assert_window(audit_context.run(config, _MCP_TOOLS), 200_000, [])


@pytest.mark.parametrize("user", [_env(_SMALL), {**_env(_SMALL), "model": _LARGE}])
def test_env_block_of_user_settings_decides_without_a_project_dir(tmp_path, user):
    config, _, _ = _write_settings(tmp_path, None, None, user)

    _assert_window(audit_context.run(config, _MCP_TOOLS), 200_000, [])


@pytest.mark.parametrize(
    "model, window",
    [
        ("claude-haiku-4-5-20251001", 200_000),
        ("claude-opus-4-5", 200_000),
        ("haiku", 400_000),
    ],
)
def test_window_covers_dated_ids_older_ids_and_other_aliases(tmp_path, model, window):
    config, _, _ = _write_settings(tmp_path, None, None, {"model": model})

    _assert_window(audit_context.run(config, _MCP_TOOLS), window, [])


@pytest.mark.parametrize(
    "malformed, following",
    [
        ({"env": None, "model": _SMALL}, {"model": _LARGE}),
        ({"env": []}, {"model": _SMALL}),
        ({"model": ["x"]}, {"model": _SMALL}),
    ],
)
@pytest.mark.parametrize("position", [0, 1])
def test_malformed_value_in_project_settings_is_passed_over(
    tmp_path, malformed, following, position
):
    contents = [None] * position + [malformed, following]
    config, project, _ = _write_settings(tmp_path, *contents)

    # The file itself is a usable object, so it is not listed as skipped.
    _assert_window(audit_context.run(config, _MCP_TOOLS, project_dir=project), 200_000, [])


@pytest.mark.parametrize("user, window", [({}, 400_000), ({"model": _LARGE}, 1_000_000)])
@pytest.mark.parametrize("is_cli", [False, True])
def test_settings_of_a_parent_folder_are_not_used(
    tmp_path, monkeypatch, capsys, user, window, is_cli
):
    config = tmp_path / "config"
    child = tmp_path / "child"  # has no .claude of its own
    for folder in (config, child, tmp_path / ".claude"):
        folder.mkdir()
    (config / "settings.json").write_text(json.dumps(user))
    for name in ("settings.local.json", "settings.json"):
        (tmp_path / ".claude" / name).write_text(json.dumps({"model": _SMALL}))

    if is_cli:
        monkeypatch.chdir(child)
        res = _run_main(monkeypatch, capsys, config)
    else:
        res = audit_context.run(config, _MCP_TOOLS, project_dir=child)

    _assert_window(res, window, [])


@contextmanager
def _fail_when_blocked():
    def on_alarm(signum, frame):
        pytest.fail("audit blocked on a settings file")

    previous = signal.signal(signal.SIGALRM, on_alarm)
    signal.alarm(10)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


def _make_fifo(path: Path) -> None:
    os.mkfifo(path)


def _nest_deeply(path: Path) -> None:
    nested = "[" * 200_000 + "]" * 200_000
    path.write_text(f'{{"model": "{_LARGE}", "x": {nested}}}')


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="os.mkfifo unavailable")
@pytest.mark.parametrize("break_it", [_make_fifo, _nest_deeply])
@pytest.mark.parametrize("broken", [0, 1])
def test_project_fifo_or_deep_json_is_skipped_and_the_others_decide(tmp_path, break_it, broken):
    contents = [{"model": _SMALL}] * 3
    contents[broken] = None
    config, project, paths = _write_settings(tmp_path, *contents)
    break_it(paths[broken])

    with _fail_when_blocked():
        res = audit_context.run(config, _MCP_TOOLS, project_dir=project)

    _assert_window(res, 200_000, [paths[broken]])


@pytest.mark.parametrize("is_cli", [False, True])
def test_explicit_window_of_zero_wins_and_has_no_percentage(tmp_path, monkeypatch, capsys, is_cli):
    config, project, _ = _write_settings(tmp_path, *[{"model": _SMALL}] * 3)
    monkeypatch.setenv("ANTHROPIC_MODEL", _LARGE)

    if is_cli:
        flags = ["--context-window", "0", "--project-dir", str(project)]
        res = _run_main(monkeypatch, capsys, config, *flags)
    else:
        res = audit_context.run(config, _MCP_TOOLS, 0, project)

    assert res["window"] == 0
    assert res["pct_of_window"] is None


# 1M, 1 million, 200K, 1_000_000, 200,000 and the like; the model suffix [1m] is no window.
_OLD_WINDOW = re.compile(
    r"(?<![\w.\[])(?:1\s?m(?:illion)?|200\s?k|1[_,.\s]?000[_,.\s]?000|200[_,.\s]?000)\b",
    re.IGNORECASE,
)


def test_context_window_help_states_the_old_rule_in_no_spelling(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["audit_context.py", "--help"])
    with pytest.raises(SystemExit):
        audit_context.main()

    # The entry of the option, from its own line to the next option.
    text = capsys.readouterr().out
    entry = re.search(r"^ +--context-window\b.*?(?=^ +-|\Z)", text, re.MULTILINE | re.DOTALL)

    assert entry is not None
    assert _OLD_WINDOW.findall(entry[0]) == []
    for spelling in ("1M", "200K", "1000000", "1_000_000", "200000", "200,000"):
        assert _OLD_WINDOW.search(f"default {spelling} tokens")  # control: the pattern sees it
