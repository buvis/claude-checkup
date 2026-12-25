"""pytest config: put this scripts/ dir on sys.path so tests can import the modules."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))


@pytest.fixture
def write_json():
    """Write data as JSON, creating parent folders; returns the path."""

    def _write(path: Path, data) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    return _write


@pytest.fixture
def config(tmp_path, monkeypatch):
    """An empty config dir to pass explicitly; the default config dir is elsewhere."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "default-cfg"))
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    return cfg


@pytest.fixture
def fake_claude(monkeypatch):
    """Replace subprocess.run with a claude CLI that prints stdout or raises error."""

    def _install(stdout: str = "2.1.357 (Claude Code)\n", error=None) -> list:
        calls = []

        def fake_run(*args, **kwargs):
            argv = args[0] if args else kwargs["args"]
            calls.append((argv, kwargs))
            if error is not None:
                raise error
            return subprocess.CompletedProcess(argv, 0, stdout, "")

        monkeypatch.setattr(subprocess, "run", fake_run)
        return calls

    return _install


@pytest.fixture
def hook_settings():
    """Build settings.json content with one hook entry per command."""

    def _build(*commands: str) -> dict:
        return {"hooks": {"PreToolUse": [
            {"matcher": "Bash", "hooks": [{"type": "command", "command": command}]}
            for command in commands
        ]}}

    return _build
