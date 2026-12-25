"""Tests for audit_prefix.run_probe(): the claude -p call and transcript resolution."""

from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

import audit_prefix
import pytest


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    cfg = tmp_path / "cfg"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(cfg))
    return cfg


def _project(tmp_path: Path, name: str) -> Path:
    project = tmp_path / name
    project.mkdir(parents=True)
    return project


def _transcripts(cfg: Path, project: Path) -> Path:
    return cfg / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(project.absolute()))


def _write(path: Path, age: float | None = None) -> Path:
    """Write a transcript; age is seconds before now (negative: after now)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}\n")
    if age is not None:
        stamp = time.time() - age
        os.utime(path, (stamp, stamp))
    return path


def _fake_claude(monkeypatch, writes=(), returncode=0, error=None) -> list:
    """Replace subprocess.run; writes is (path, age) pairs made during the probe."""
    calls = []

    def fake_run(*args, **kwargs):
        argv = args[0] if args else kwargs["args"]
        calls.append((argv, kwargs))
        time.sleep(0.05)  # keep file mtimes clear of coarse filesystem clocks
        for path, age in writes:
            _write(path, age)
        time.sleep(0.05)
        if error is not None:
            raise error
        if returncode and kwargs.get("check"):
            raise subprocess.CalledProcessError(returncode, argv, "", "boom")
        text = kwargs.get("text") or kwargs.get("encoding")
        out, err = ("ok", "boom") if text else (b"ok", b"boom")
        return subprocess.CompletedProcess(argv, returncode, out, err)

    monkeypatch.setattr(audit_prefix.subprocess, "run", fake_run)
    return calls


@pytest.mark.parametrize("name", ["alpha", "nested/my_app.v2 (x)"])
def test_runs_claude_in_project_with_120s_timeout_and_returns_its_transcript(
        tmp_path, monkeypatch, config, name):
    project = _project(tmp_path, name)
    transcript = _transcripts(config, project) / "session.jsonl"
    calls = _fake_claude(monkeypatch, writes=[(transcript, None)])

    result = audit_prefix.run_probe(project)

    assert result == transcript
    assert len(calls) == 1
    argv, kwargs = calls[0]
    assert argv == ["claude", "-p", "reply ok"]
    assert Path(kwargs["cwd"]) == project
    assert kwargs["timeout"] == 120
    assert not kwargs.get("shell")


def test_encodes_the_absolute_path_of_a_relative_project(
        tmp_path, monkeypatch, config):
    project = _project(tmp_path, "rel_proj")
    monkeypatch.chdir(tmp_path)
    transcript = _transcripts(config, project) / "session.jsonl"
    calls = _fake_claude(monkeypatch, writes=[(transcript, None)])

    result = audit_prefix.run_probe(Path("rel_proj"))

    assert result.resolve() == transcript
    assert Path(calls[0][1]["cwd"]).resolve() == project


def test_looks_under_home_dot_claude_when_config_dir_is_unset(
        tmp_path, monkeypatch, config):
    monkeypatch.delenv("CLAUDE_CONFIG_DIR")
    project = _project(tmp_path, "homed")
    default_cfg = tmp_path / "home" / ".claude"
    transcript = _transcripts(default_cfg, project) / "session.jsonl"
    _fake_claude(monkeypatch, writes=[(transcript, None)])

    assert audit_prefix.run_probe(project) == transcript


@pytest.mark.parametrize("newest, other", [("aaa", "mmm"), ("zzz", "mmm")])
def test_returns_the_newest_jsonl_directly_in_the_project_dir(
        tmp_path, monkeypatch, config, newest, other):
    project = _project(tmp_path, "proj")
    folder = _transcripts(config, project)
    _write(folder / "old.jsonl", age=3600)
    _fake_claude(monkeypatch, writes=[
        (folder / f"{newest}.jsonl", -20),
        (folder / f"{other}.jsonl", -10),
        (folder / "notes.json", -30),
        (folder / "x.jsonl.bak", -30),
        (folder / "sub" / "agent.jsonl", -30),
        (_transcripts(config, project).with_name(folder.name + "-other") / "n.jsonl", -40),
    ])

    assert audit_prefix.run_probe(project) == folder / f"{newest}.jsonl"


@pytest.mark.parametrize("has_stale", [True, False])
def test_fails_when_the_probe_wrote_no_transcript_for_this_project(
        tmp_path, monkeypatch, config, has_stale):
    project = _project(tmp_path, "proj")
    folder = _transcripts(config, project)
    if has_stale:
        _write(folder / "stale.jsonl", age=5)
    foreign = [
        _transcripts(config, _project(tmp_path, name)) / "fresh.jsonl"
        for name in ("proj-two", "elsewhere/proj")
    ]
    _fake_claude(monkeypatch, writes=[(path, None) for path in foreign])

    with pytest.raises(audit_prefix.ProbeError) as excinfo:
        audit_prefix.run_probe(project)

    assert len(str(excinfo.value).split()) >= 2


def _exit_1(stdout: bytes, stderr: bytes) -> subprocess.CalledProcessError:
    return subprocess.CalledProcessError(1, ["claude", "-p", "reply ok"], stdout, stderr)


@pytest.mark.parametrize("stdout, stderr, expected, absent", [
    (b"out-noise", b"auth token expired", "auth token expired", "out-noise"),
    (b"out-noise", b"x" * 100_000 + b"LAST-ERR-LINE", "LAST-ERR-LINE", "out-noise"),
    (b"quota exhausted", b"", "quota exhausted", None),
    (b"y" * 100_000 + b"LAST-OUT-LINE", b"", "LAST-OUT-LINE", None),
])
def test_probe_error_carries_a_bounded_tail_of_the_claude_output(
        tmp_path, monkeypatch, config, stdout, stderr, expected, absent):
    _fake_claude(monkeypatch, error=_exit_1(stdout, stderr))

    with pytest.raises(audit_prefix.ProbeError) as caught:
        audit_prefix.run_probe(_project(tmp_path, "proj"))

    message = str(caught.value)
    assert expected in message
    assert len(message) < 5000
    if absent:
        assert absent not in message


def test_probe_gives_claude_no_stdin(tmp_path, monkeypatch, config):
    calls = _fake_claude(monkeypatch, error=_exit_1(b"", b"boom"))

    with pytest.raises(audit_prefix.ProbeError):
        audit_prefix.run_probe(_project(tmp_path, "proj"))

    assert calls
    assert all(kw.get("stdin") == subprocess.DEVNULL for _, kw in calls)


FAILURES = {
    "exit-1": {"returncode": 1},
    "exit-2": {"returncode": 2},
    "timeout": {"error": subprocess.TimeoutExpired(["claude", "-p", "reply ok"], 120)},
    "no-binary": {"error": FileNotFoundError(2, "No such file or directory", "claude")},
}


@pytest.mark.parametrize("failure", FAILURES.values(), ids=FAILURES.keys())
def test_failed_claude_run_raises_probe_error_despite_a_fresh_transcript(
        tmp_path, monkeypatch, config, failure):
    project = _project(tmp_path, "proj")
    transcript = _transcripts(config, project) / "partial.jsonl"
    _fake_claude(monkeypatch, writes=[(transcript, None)], **failure)

    with pytest.raises(audit_prefix.ProbeError) as excinfo:
        audit_prefix.run_probe(project)

    assert len(str(excinfo.value).split()) >= 2


@pytest.mark.parametrize("failure", [*FAILURES.values(), {}],
                         ids=[*FAILURES.keys(), "no-transcript"])
@pytest.mark.parametrize("existing", [None, '{"kept": 1}\n{"kept": 2}\n'])
def test_main_reports_probe_failure_on_stderr_and_records_no_history(
        tmp_path, monkeypatch, config, capsys, failure, existing):
    monkeypatch.chdir(_project(tmp_path, "proj"))
    history = tmp_path / "history.jsonl"
    if existing is not None:
        history.write_text(existing)
    _fake_claude(monkeypatch, **failure)

    code = audit_prefix.main(["--json-only", "--history", str(history)])

    out, err = capsys.readouterr()
    assert code == 1
    assert out == ""
    assert err.strip()
    assert "Traceback" not in err
    assert (history.read_text() if history.exists() else None) == existing
