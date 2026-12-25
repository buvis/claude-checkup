"""pytest config: put this scripts/ dir on sys.path so tests can import the modules."""

import builtins
import json
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))


@pytest.fixture
def home(tmp_path, monkeypatch):
    """Point HOME into the fixture tree so no test reads the real ~/.claude.json."""
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    return path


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
def write():
    def _write(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())

    return _write


@pytest.fixture
def plugin_manifest():
    def _plugin_manifest(config, key, version):
        name, marketplace = key.split("@")
        cache = config / "plugins" / "cache" / marketplace / name / version
        return cache / ".claude-plugin" / "plugin.json"

    return _plugin_manifest


@pytest.fixture
def install(write):
    def _install(config, versions):
        records = {key: [{"version": version}] for key, version in versions.items()}
        write(config / "plugins" / "installed_plugins.json", {"version": 2, "plugins": records})

    return _install
