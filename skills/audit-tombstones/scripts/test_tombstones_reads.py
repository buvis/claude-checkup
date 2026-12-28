"""Tests for tombstones: bounded file reads and the settings scan helpers."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import tombstones
from test_tombstones import (INCOMPLETE, _entry, _high, _hook, _lines, _register,
                             _run, _settings, env)

SCRIPTS = Path(__file__).parent


def _subprocess(*argv: str) -> subprocess.CompletedProcess:
    """Run Python apart from the suite, so a wait on a pipe fails instead of hanging."""
    return subprocess.run([sys.executable, *argv], capture_output=True, text=True,
                          timeout=30, check=False, cwd=SCRIPTS)


def _cli(env) -> subprocess.CompletedProcess:
    return _subprocess(
        str(SCRIPTS / "tombstones.py"), "--register", str(env.register),
        "--config-dir", str(env.cfg), "--project-dir", str(env.project))


# --- read_limited -----------------------------------------------------------


def test_read_limit_is_five_mebibytes():
    assert tombstones.MAX_BYTES == 5 * 1024 * 1024


@pytest.mark.parametrize("content", [
    b"", b"one", b"two\x00\xff\r\nlines\n", b"abc" * 100_000,
], ids=["empty", "short", "binary", "long"])
def test_regular_file_is_read_whole_directly_and_through_a_link(env, content):
    target, link = env.hooks / "data", env.hooks / "link"
    target.write_bytes(content)
    link.symlink_to(target)

    assert tombstones.read_limited(target) == content
    assert tombstones.read_limited(link) == content


@pytest.mark.parametrize("limit", [4, 9])
def test_file_of_the_limit_is_read_and_one_byte_more_is_refused(
        env, monkeypatch, limit):
    monkeypatch.setattr(tombstones, "MAX_BYTES", limit)
    exact, over = env.hooks / "exact", env.hooks / "over"
    exact.write_bytes(b"x" * limit)
    over.write_bytes(b"x" * (limit + 1))

    assert tombstones.read_limited(exact) == b"x" * limit
    with pytest.raises(OSError):
        tombstones.read_limited(over)


@pytest.mark.parametrize("path, error", [
    ("missing", FileNotFoundError),
    (".", OSError),
    ("/dev/null", OSError),
])
def test_path_that_is_no_regular_file_raises_os_error(env, path, error):
    with pytest.raises(error):
        tombstones.read_limited(env.hooks / path)


@pytest.mark.parametrize("through_link", [False, True])
def test_pipe_without_a_writer_raises_os_error_and_does_not_wait(env, through_link):
    pipe, link = env.hooks / "pipe", env.hooks / "link"
    os.mkfifo(pipe)
    link.symlink_to(pipe)
    code = (
        "import sys, pathlib, tombstones\n"
        "try:\n"
        "    tombstones.read_limited(pathlib.Path(sys.argv[1]))\n"
        "except OSError:\n"
        "    print('refused')\n")

    done = _subprocess("-c", code, str(link if through_link else pipe))

    assert (done.returncode, done.stdout) == (0, "refused\n"), done.stderr


# --- register and settings reads --------------------------------------------


def test_pipe_as_register_exits_one_with_one_stderr_line(env):
    env.register.parent.mkdir()
    os.mkfifo(env.register)

    done = _cli(env)

    assert (done.returncode, done.stdout) == (1, ""), done.stderr
    [line] = done.stderr.splitlines()
    assert "cannot use register" in line


@pytest.mark.parametrize("name, other", [
    ("settings.json", "settings.local.json"),
    ("settings.local.json", "settings.json"),
])
def test_pipe_as_settings_file_is_incomplete_and_other_files_are_still_read(
        env, name, other):
    _register(env, _entry("/hooks/pidash.py"))
    readable = _settings(env.cfg / other, _hook("/hooks/pidash.py"))
    os.mkfifo(env.cfg / name)

    done = _cli(env)

    assert done.returncode == 0, done.stderr
    high, info = _lines(done.stdout)
    # The CLI counts the age from today, so only the number of days may differ.
    assert (re.sub(r"\(\d+ days\)", "", high)
            == re.sub(r"\(\d+ days\)", "", _high(readable, "/hooks/pidash.py")))
    assert info.startswith(f"{INCOMPLETE}cannot read {env.cfg / name}")


def test_register_over_the_limit_is_refused_and_one_at_the_limit_loads(
        env, monkeypatch, capsys):
    _register(env, _entry("/gone/a"), _entry("/gone/b", name="lantern"))
    size = env.register.stat().st_size
    monkeypatch.setattr(tombstones, "MAX_BYTES", size)

    entries, findings = tombstones.load_register(env.register)

    assert ([entry.name for entry in entries], findings) == (["pidash", "lantern"], [])

    monkeypatch.setattr(tombstones, "MAX_BYTES", size - 1)
    with pytest.raises(tombstones.RegisterError):
        tombstones.load_register(env.register)
    code = tombstones.main(["--register", str(env.register)])
    out, err = capsys.readouterr()
    assert (code, out) == (1, "")
    [line] = err.splitlines()
    assert "cannot use register" in line


def test_settings_file_over_the_limit_is_incomplete_and_a_smaller_one_is_read(
        env, monkeypatch):
    _register(env, _entry("/hooks/pidash.py"))
    small = _settings(env.cfg / "settings.json", _hook("/hooks/pidash.py"))
    big = _settings(env.cfg / "settings.local.json",
                    _hook("/hooks/pidash.py " + "x" * 2000))
    monkeypatch.setattr(tombstones, "MAX_BYTES", 1000)

    commands, findings = tombstones.settings_commands(env.cfg, env.project)

    assert commands == [(str(small), "Stop", "/hooks/pidash.py", None)]
    assert str(big) in str(findings)
    high, info = _lines(_run(env))
    assert high == _high(small, "/hooks/pidash.py")
    assert info.startswith(f"{INCOMPLETE}cannot read {big}")


# --- known_dirs and resolved_registrations ----------------------------------


@pytest.mark.parametrize("home, config, project", [
    ("home", "cfg", "project"), ("hooks", "project", "cfg"),
])
def test_known_dirs_take_home_from_environment_and_the_rest_from_arguments(
        env, monkeypatch, home, config, project):
    monkeypatch.setenv("HOME", str(getattr(env, home)))
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(env.home / "decoy"))

    dirs = tombstones.known_dirs(getattr(env, config), getattr(env, project))

    assert dirs == {"HOME": str(getattr(env, home)),
                    "CLAUDE_CONFIG_DIR": str(getattr(env, config)),
                    "CLAUDE_PROJECT_DIR": str(getattr(env, project))}


def test_registrations_resolve_each_command_with_the_given_directories():
    dirs = {"HOME": "/h", "CLAUDE_CONFIG_DIR": "/c", "CLAUDE_PROJECT_DIR": "/p"}
    commands = [
        ("/s/one.json", "Stop", "python3 $HOME/a.py", None),
        ("/s/two.json", "Start", "${CLAUDE_CONFIG_DIR}/b.sh",
         ("$CLAUDE_PROJECT_DIR/c.sh",))]

    registrations, findings = tombstones.resolved_registrations(commands, dirs)

    first, second = registrations
    assert first[:2] == ("/s/one.json", "Stop")
    assert second[:2] == ("/s/two.json", "Start")
    assert "/h/a.py" in first[2]
    assert {"/c/b.sh", "/p/c.sh"} <= second[2]
    assert "/c/b.sh" not in first[2]
    assert findings == []
    assert tombstones.resolved_registrations([], dirs) == ([], [])


# --- is_unclear -------------------------------------------------------------


@pytest.mark.parametrize("command, args", [
    ("", None),
    ("", ()),
    ("python3 /hooks/old.py", None),
    ("~/.claude/old.py", None),
    ("./hooks/.hidden/a.b.py", None),
    (".", (".",)),
    ("a.", (".b",)),
    ("$HOME/a.py", None),
    ("${HOME}/a.py", None),
    ("$CLAUDE_CONFIG_DIR/a.py", None),
    ("${CLAUDE_CONFIG_DIR}/a.py", None),
    ("$CLAUDE_PROJECT_DIR/a.py", None),
    ("${CLAUDE_PROJECT_DIR}/a.py", None),
    ('"$HOME"/a ${HOME}/b', ("$CLAUDE_PROJECT_DIR", "${CLAUDE_CONFIG_DIR}/c")),
    ("python3", ("-u", "/hooks/old.py", "")),
])
def test_plain_text_and_known_variables_are_clear(command, args):
    assert tombstones.is_unclear(command, args) is False


@pytest.mark.parametrize("text", [
    "..", "/hooks/../old.py", "/hooks/*.py", "/hooks/old.p?", "/hooks/[a",
    "/hooks/a]", "/hooks/{a", "/hooks/a}", "$", "`which x`", "a\\ b", "a\0b",
    "$USER/a.py", "${HOMEDIR}/a.py", "$HOMEDIR/a.py", "$(pwd)/a.py",
    "${HOME:-/x}/a.py", "$HOME/*.py", "${HOME}/../a.py",
])
@pytest.mark.parametrize("place", ["command", "shell", "first arg", "last arg"])
def test_dot_dot_wildcards_and_unknown_expansions_are_unclear(text, place):
    command, args = {
        "command": (text, ("/clear",)),
        "shell": (f"run {text} --now", None),
        "first arg": ("run", (text, "/clear")),
        "last arg": ("run", ("/clear", "-u", text)),
    }[place]

    assert tombstones.is_unclear(command, args) is True
