"""Tests for CLAUDE.md files that exist but cannot be read by the secrets scan."""

from __future__ import annotations

import builtins
import json
import sys
from pathlib import Path

import pytest

import audit_config
import checks_security
from findings import Finding

pytestmark = pytest.mark.usefixtures("home")

TITLE = "could not scan for secrets; scan incomplete"
SECRET_TITLE = "hardcoded GitHub personal access token in CLAUDE.md"
SECRET = "ghp_" + "a1" * 18
BAD_BYTES = b"\xff\xfehello\n"
BAD_START = "unreadable: 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte"
BAD_INNER_BYTES = b"# \xe9 \nhello\n"
BAD_INNER = "unreadable: 'utf-8' codec can't decode byte 0xe9 in position 2: invalid continuation byte"
HEALTHY = "# caf\u00e9\nnothing secret here\n".encode()
SECRET_ON_LINE_1 = f"{SECRET}\n".encode()
SECRET_ON_LINE_3 = f"# notes\n\ntoken: {SECRET}\n".encode()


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


def _project(config, name):
    return config / "projects" / name / "CLAUDE.md"


def _finding(md):
    return Finding("INFO", TITLE, "", str(md), audit="config")


def _incomplete(findings):
    return sorted((f for f in findings if f.title == TITLE), key=lambda f: f.file)


def _secrets(findings):
    return sorted((f.severity, f.title, f.file, f.line) for f in findings if f.title != TITLE)


def _secret(md, line):
    return ("CRITICAL", SECRET_TITLE, str(md), line)


def _by_file(entries):
    return sorted(entries, key=lambda entry: entry["file"])


@pytest.mark.parametrize(("payload", "reason"), [(BAD_BYTES, BAD_START), (BAD_INNER_BYTES, BAD_INNER)])
def test_reports_a_non_utf8_global_file_and_still_finds_secrets_elsewhere(config, write, payload, reason):
    bad = config / "CLAUDE.md"
    write(bad, payload)
    write(_project(config, "a"), SECRET_ON_LINE_1)
    write(_project(config, "b"), SECRET_ON_LINE_3)
    skipped = []

    findings = checks_security.check_secrets(config, skipped)

    assert _incomplete(findings) == [_finding(bad)]
    assert _secrets(findings) == [_secret(_project(config, "a"), 1), _secret(_project(config, "b"), 3)]
    assert skipped == [{"file": str(bad), "reason": reason}]


def test_lists_every_unreadable_file_and_no_readable_one(config, write):
    bad = [_project(config, name) for name in ("a", "c", "e", "g", "i")]
    for md in bad:
        write(md, BAD_BYTES)
    write(config / "CLAUDE.md", SECRET_ON_LINE_3)
    write(_project(config, "b"), HEALTHY)
    write(_project(config, "j"), SECRET_ON_LINE_1)
    earlier = {"file": str(config / "settings.json"), "reason": "not a JSON object"}
    skipped = [earlier]

    findings = checks_security.check_secrets(config, skipped)

    assert _incomplete(findings) == [_finding(md) for md in bad]
    assert _secrets(findings) == [_secret(config / "CLAUDE.md", 3), _secret(_project(config, "j"), 1)]
    assert skipped[0] == earlier
    assert _by_file(skipped[1:]) == [{"file": str(md), "reason": BAD_START} for md in bad]


def test_reports_an_unreadable_file_when_no_skipped_list_is_given(config, write):
    bad = _project(config, "a")
    write(bad, BAD_BYTES)

    assert checks_security.check_secrets(config) == [_finding(bad)]


@pytest.mark.parametrize(
    "error",
    [PermissionError(13, "Permission denied"), OSError(5, "Input/output error")],
)
def test_reports_an_os_error_while_reading_a_file(config, write, refuse_read, error):
    bad = _project(config, "a")
    write(bad, HEALTHY)
    write(_project(config, "b"), SECRET_ON_LINE_1)
    refuse_read(bad, error)
    skipped = []

    findings = checks_security.check_secrets(config, skipped)

    assert _incomplete(findings) == [_finding(bad)]
    assert _secrets(findings) == [_secret(_project(config, "b"), 1)]
    assert skipped == [{"file": str(bad), "reason": f"unreadable: {error}"}]


@pytest.mark.parametrize("kind", ["directory", "self-referencing-symlink"])
def test_reports_a_global_path_that_exists_but_cannot_be_opened(config, kind):
    bad = config / "CLAUDE.md"
    config.mkdir()
    if kind == "directory":
        bad.mkdir()
    else:
        bad.symlink_to(bad)
    skipped = []

    findings = checks_security.check_secrets(config, skipped)

    assert findings == [_finding(bad)]
    [entry] = skipped
    assert entry["file"] == str(bad)
    assert entry["reason"].startswith("unreadable: ")
    assert str(bad) in entry["reason"]


@pytest.mark.parametrize(
    "error",
    [FileNotFoundError(2, "No such file or directory"), NotADirectoryError(20, "Not a directory")],
)
def test_stays_silent_when_a_file_is_gone_at_read_time(config, write, refuse_read, error):
    gone = _project(config, "a")
    write(gone, HEALTHY)
    write(_project(config, "b"), SECRET_ON_LINE_1)
    refuse_read(gone, error)
    skipped = []

    findings = checks_security.check_secrets(config, skipped)

    assert _incomplete(findings) == []
    assert _secrets(findings) == [_secret(_project(config, "b"), 1)]
    assert skipped == []


@pytest.mark.parametrize("layout", ["no-config-dir", "empty-project", "dangling-symlink", "other-names"])
def test_reports_and_lists_nothing_when_there_is_no_claude_md(tmp_path, config, write, layout):
    if layout == "empty-project":
        _project(config, "a").parent.mkdir(parents=True)
    elif layout == "dangling-symlink":
        config.mkdir()
        (config / "CLAUDE.md").symlink_to(tmp_path / "gone.md")
    elif layout == "other-names":
        write(config / "CLAUDE.md.bak", BAD_BYTES)
        write(_project(config, "a").with_name("CLAUDE.local.md"), BAD_BYTES)
    skipped = []

    assert checks_security.check_secrets(config, skipped) == []
    assert skipped == []


def test_run_lists_an_unreadable_claude_md_beside_a_broken_settings_file(tmp_path, config, write):
    bad = _project(config, "a")
    write(bad, BAD_BYTES)
    broken = tmp_path / "repo" / ".claude" / "settings.json"
    write(broken, b"[]")

    result = audit_config.run(config, tmp_path / "repo")

    assert _by_file(result["scanned"]["skipped"]) == _by_file(
        [
            {"file": str(bad), "reason": BAD_START},
            {"file": str(broken), "reason": "not a JSON object"},
        ]
    )


def test_printed_report_lists_an_unreadable_claude_md(tmp_path, config, write, monkeypatch, capsys):
    bad = config / "CLAUDE.md"
    write(bad, BAD_INNER_BYTES)
    argv = ["audit_config.py", "--config-dir", str(config), "--project-dir", str(tmp_path / "repo")]
    monkeypatch.setattr(sys, "argv", argv)

    audit_config.main()

    report = json.loads(capsys.readouterr().out)
    assert report["scanned"]["skipped"] == [{"file": str(bad), "reason": BAD_INNER}]
    fields = ("severity", "title", "fix", "file", "audit")
    found = [tuple(f[name] for name in fields) for f in report["findings"] if f["title"] == TITLE]
    assert found == [("INFO", TITLE, "", str(bad), "config")]
