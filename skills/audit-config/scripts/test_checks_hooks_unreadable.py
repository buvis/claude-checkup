"""Tests for hook scripts that exist but cannot be read."""

from __future__ import annotations

import builtins
import json
import os
import sys
from pathlib import Path

import pytest

import audit_config
import checks_hooks
from findings import Finding

pytestmark = pytest.mark.usefixtures("home")

TITLE = "hook script exists but could not be read; not scanned - the hook likely fails at runtime too"
FIX = "Fix the file's permissions or encoding, then re-run"
BAD_BYTES = b"\xff\xfeprint(1)\n"
BAD_START = "unreadable: 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte"
BAD_INNER_BYTES = b"# \xe9 \nprint(1)\n"
BAD_INNER = "unreadable: 'utf-8' codec can't decode byte 0xe9 in position 2: invalid continuation byte"
HEALTHY = "# caf\u00e9\nprint(1)\n".encode()


@pytest.fixture
def config(tmp_path):
    return tmp_path / "claude"


@pytest.fixture
def refuse_read(monkeypatch):
    """Make every read of one path raise the given error; other paths read normally."""

    def _refuse_read(path, error):
        def refuse(real):
            def _open(target, *args, **kwargs):
                if str(target) == str(path):
                    raise error
                return real(target, *args, **kwargs)

            return _open

        # Refuse the read whichever file API is used; chmod would not stop root.
        for owner, name in ((Path, "read_text"), (Path, "read_bytes"), (Path, "open"), (builtins, "open")):
            monkeypatch.setattr(owner, name, refuse(getattr(owner, name)))

    return _refuse_read


@pytest.fixture
def lock_dir():
    """Make directories unsearchable for one test, then restore their modes."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        pytest.skip("root can search a mode 0 directory")
    locked = []

    def _lock_dir(directory):
        locked.append((directory, directory.stat().st_mode))
        directory.chmod(0)

    yield _lock_dir
    for directory, mode in locked:
        directory.chmod(mode)


@pytest.fixture
def refuse_stat(monkeypatch):
    """Make Path.stat of the given paths raise their errors; other paths stat normally."""

    def _refuse_stat(errors):
        by_path = {str(path): error for path, error in errors.items()}
        real = Path.stat

        def _stat(target, *args, **kwargs):
            if str(target) in by_path:
                raise by_path[str(target)]
            return real(target, *args, **kwargs)

        monkeypatch.setattr(Path, "stat", _stat)

    return _refuse_stat


def _settings(*scripts, event="PreToolUse"):
    hooks = [{"type": "command", "command": f"python3 {script}"} for script in scripts]
    return {"hooks": {event: [{"matcher": "*", "hooks": hooks}]}}


def _finding(script):
    return Finding("HIGH", TITLE, FIX, str(script), audit="config")


def _unreadable(findings):
    return [f for f in findings if f.title == TITLE]


def _by_file(entries):
    return sorted(entries, key=lambda entry: entry["file"])


def _check(settings, config, skipped=None):
    return checks_hooks.check_hooks(settings, "settings.json", config, skipped)


def _not_found(findings):
    return [f for f in findings if f.title.startswith("hook script not found")]


def _denied(script):
    return f"unreadable: [Errno 13] Permission denied: '{script}'"


@pytest.mark.parametrize(("payload", "reason"), [(BAD_BYTES, BAD_START), (BAD_INNER_BYTES, BAD_INNER)])
def test_reports_and_lists_a_script_that_is_not_utf8(tmp_path, config, write, payload, reason):
    script = tmp_path / "hook.py"
    write(script, payload)
    skipped = []

    findings = _check(_settings(script), config, skipped)

    assert _unreadable(findings) == [_finding(script)]
    assert skipped == [{"file": str(script), "reason": reason}]


def test_reports_a_script_that_is_not_utf8_when_no_skipped_list_is_given(tmp_path, config, write):
    script = tmp_path / "hook.py"
    write(script, BAD_BYTES)

    findings = checks_hooks.check_hooks(_settings(script), "settings.json", config)

    assert _unreadable(findings) == [_finding(script)]
    assert _unreadable(checks_hooks._scan_script(script, "Stop")) == [_finding(script)]


def test_lists_every_unreadable_script_and_no_healthy_one(tmp_path, config, write):
    # Same basename in different directories, and several broken the same way.
    bad = [tmp_path / name / "hook.py" for name in ("a", "b", "c", "d", "e")]
    for script in bad:
        write(script, BAD_BYTES)
    healthy = [tmp_path / "a" / "my-hook.py", tmp_path / "f" / "hook.py"]
    for script in healthy:
        write(script, HEALTHY)
    earlier = {"file": str(tmp_path / "settings.json"), "reason": "not a JSON object"}
    skipped = [earlier]

    findings = _check(_settings(healthy[0], *bad, healthy[1]), config, skipped)

    assert sorted(_unreadable(findings), key=lambda f: f.file) == [_finding(s) for s in bad]
    assert skipped[0] == earlier
    assert _by_file(skipped[1:]) == [{"file": str(s), "reason": BAD_START} for s in bad]


@pytest.mark.parametrize("settings", [{}, {"hooks": {}}])
def test_lists_nothing_when_there_are_no_hooks(config, settings):
    skipped = []

    assert _unreadable(_check(settings, config, skipped)) == []
    assert skipped == []


def test_lists_a_script_shared_by_several_hooks_once(tmp_path, config, write):
    script = tmp_path / "hook.py"
    write(script, BAD_BYTES)
    settings = _settings(script, script)
    settings["hooks"]["Stop"] = _settings(script, event="Stop")["hooks"]["Stop"]
    skipped = []

    findings = _check(settings, config, skipped)
    findings += _check(_settings(script, event="PostToolUse"), config, skipped)

    assert set(_unreadable(findings)) == {_finding(script)}
    assert skipped == [{"file": str(script), "reason": BAD_START}]


def test_scan_reports_a_directory_in_place_of_the_script(tmp_path):
    script = tmp_path / "hook.py"
    script.mkdir()
    skipped = []

    findings = checks_hooks._scan_script(script, "PreToolUse", skipped)

    assert findings == [_finding(script)]
    [entry] = skipped
    assert entry["file"] == str(script)
    assert entry["reason"].startswith("unreadable: ")
    assert str(script) in entry["reason"]


@pytest.mark.parametrize(
    ("number", "message"),
    [(13, "Permission denied"), (5, "Input/output error")],
)
def test_reports_an_os_error_while_reading_the_script(tmp_path, config, write, refuse_read, number, message):
    script = tmp_path / "hook.py"
    write(script, HEALTHY)
    refuse_read(script, OSError(number, message, str(script)))
    skipped = []

    findings = _check(_settings(script), config, skipped)

    assert _unreadable(findings) == [_finding(script)]
    reason = f"unreadable: [Errno {number}] {message}: '{script}'"
    assert skipped == [{"file": str(script), "reason": reason}]


def test_scan_reports_a_self_referencing_symlink(tmp_path):
    script = tmp_path / "hook.py"
    script.symlink_to(script)
    skipped = []

    findings = checks_hooks._scan_script(script, "PreToolUse", skipped)

    assert findings == [_finding(script)]
    [entry] = skipped
    assert entry["file"] == str(script)
    assert entry["reason"].startswith("unreadable: ")


@pytest.mark.parametrize(
    "error",
    [FileNotFoundError(2, "No such file or directory"), NotADirectoryError(20, "Not a directory")],
)
def test_scan_stays_silent_when_the_script_vanishes_before_the_read(tmp_path, write, refuse_read, error):
    script = tmp_path / "hook.py"
    write(script, HEALTHY)
    refuse_read(script, error)
    skipped = []

    assert checks_hooks._scan_script(script, "PreToolUse", skipped) == []
    assert skipped == []


@pytest.mark.parametrize("kind", ["absent", "dangling-symlink", "directory"])
def test_reports_a_missing_script_as_not_found_and_does_not_list_it(tmp_path, config, kind):
    script = tmp_path / "hook.py"
    if kind == "dangling-symlink":
        script.symlink_to(tmp_path / "gone.py")
    elif kind == "directory":
        script.mkdir()
    skipped = []

    findings = _check(_settings(script), config, skipped)

    [finding] = [f for f in findings if f.title == f"hook script not found: {script}"]
    assert finding.severity == "CRITICAL"
    assert _unreadable(findings) == []
    assert skipped == []


def test_run_lists_an_unreadable_script_once_beside_a_broken_settings_file(tmp_path, config, write):
    script = tmp_path / "hook.py"
    write(script, BAD_BYTES)
    write(config / "settings.json", _settings(script, script))
    write(config / "settings.local.json", _settings(script, event="Stop"))
    broken = tmp_path / "repo" / ".claude" / "settings.json"
    write(broken, b"[]")

    result = audit_config.run(config, tmp_path / "repo")

    assert _by_file(result["scanned"]["skipped"]) == _by_file(
        [
            {"file": str(script), "reason": BAD_START},
            {"file": str(broken), "reason": "not a JSON object"},
        ]
    )


def test_printed_report_lists_an_unreadable_script(tmp_path, config, write, monkeypatch, capsys):
    script = tmp_path / "hook.py"
    write(script, BAD_INNER_BYTES)
    write(config / "settings.json", _settings(script))
    argv = ["audit_config.py", "--config-dir", str(config), "--project-dir", str(tmp_path / "repo")]
    monkeypatch.setattr(sys, "argv", argv)

    audit_config.main()

    report = json.loads(capsys.readouterr().out)
    assert report["scanned"]["skipped"] == [{"file": str(script), "reason": BAD_INNER}]
    fields = ("severity", "title", "fix", "file", "audit")
    found = [tuple(f[name] for name in fields) for f in report["findings"] if f["title"] == TITLE]
    assert found == [("HIGH", TITLE, FIX, str(script), "config")]


@pytest.mark.parametrize("name", ["hook.py", "guard.py"])
def test_reports_a_script_behind_an_unsearchable_directory_as_unreadable(tmp_path, config, write, lock_dir, name):
    script = tmp_path / "locked" / name
    write(script, HEALTHY)
    lock_dir(script.parent)
    skipped = []

    findings = _check(_settings(script), config, skipped)

    assert _unreadable(findings) == [_finding(script)]
    assert _not_found(findings) == []
    assert skipped == [{"file": str(script), "reason": _denied(script)}]


def test_reports_an_inaccessible_script_when_no_skipped_list_is_given(tmp_path, config, write, lock_dir):
    script = tmp_path / "locked" / "hook.py"
    write(script, HEALTHY)
    lock_dir(script.parent)

    findings = checks_hooks.check_hooks(_settings(script), "settings.json", config)

    assert _unreadable(findings) == [_finding(script)]
    assert _not_found(findings) == []


def test_lists_an_inaccessible_script_shared_by_several_hooks_once(tmp_path, config, write, lock_dir):
    script = tmp_path / "locked" / "hook.py"
    write(script, HEALTHY)
    lock_dir(script.parent)
    settings = _settings(script, script)
    settings["hooks"]["Stop"] = _settings(script, event="Stop")["hooks"]["Stop"]
    skipped = []

    findings = _check(settings, config, skipped)
    findings += _check(_settings(script, event="PostToolUse"), config, skipped)

    assert set(_unreadable(findings)) == {_finding(script)}
    assert _not_found(findings) == []
    assert skipped == [{"file": str(script), "reason": _denied(script)}]


def test_tells_inaccessible_scripts_apart_from_missing_and_healthy_ones(tmp_path, config, write, lock_dir):
    locked = [tmp_path / "locked" / "hook.py", tmp_path / "locked" / "deeper" / "hook.py"]
    healthy = tmp_path / "locked-not" / "hook.py"
    for script in (*locked, healthy):
        write(script, HEALTHY)
    # One absent, one below a regular file (stat raises NotADirectoryError).
    missing = [tmp_path / "open" / "hook.py", healthy / "hook.py"]
    lock_dir(tmp_path / "locked")
    earlier = {"file": str(tmp_path / "settings.json"), "reason": "not a JSON object"}
    skipped = [earlier]

    findings = _check(_settings(missing[0], locked[0], healthy, locked[1], missing[1]), config, skipped)

    unreadable = sorted(_unreadable(findings), key=lambda f: f.file)
    assert unreadable == sorted((_finding(s) for s in locked), key=lambda f: f.file)
    assert sorted((f.severity, f.title) for f in _not_found(findings)) == sorted(
        ("CRITICAL", f"hook script not found: {s}") for s in missing
    )
    assert skipped[0] == earlier
    assert _by_file(skipped[1:]) == _by_file([{"file": str(s), "reason": _denied(s)} for s in locked])


@pytest.mark.parametrize(
    "error",
    [PermissionError(13, "Permission denied"), OSError(5, "Input/output error")],
)
def test_reports_a_script_whose_stat_fails_as_unreadable(tmp_path, config, write, refuse_stat, error):
    script = tmp_path / "hook.py"
    # Shares the refused path as a prefix; must still be scanned normally.
    neighbour = tmp_path / "hook.py.bak"
    for path in (script, neighbour):
        write(path, HEALTHY)
    refuse_stat({script: error})
    skipped = []

    findings = _check(_settings(neighbour, script), config, skipped)

    assert _unreadable(findings) == [_finding(script)]
    assert _not_found(findings) == []
    assert skipped == [{"file": str(script), "reason": f"unreadable: {error}"}]
