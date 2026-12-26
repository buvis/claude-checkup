"""pytest config: put this scripts/ dir on sys.path so tests can import the modules."""

import json
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))


class Tree:
    """A throwaway home, config dir and project dir under tmp_path."""

    def __init__(self, root):
        self.home = root / "home"
        self.config = self.home / ".claude"
        self.project = root / "repo"
        self.config.mkdir(parents=True)
        self.project.mkdir()

    def write(self, path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        elif isinstance(content, str):
            path.write_text(content, encoding="utf-8")
        else:
            path.write_text(json.dumps(content, indent=2), encoding="utf-8")
        return path

    def settings(self, content):
        return self.write(self.config / "settings.json", content)

    def commands(self, *commands):
        hooks = [{"type": "command", "command": command} for command in commands]
        return self.settings({"hooks": {"PreToolUse": [{"hooks": hooks}]}})

    def skill(self, text, name="demo", root=None):
        root = root or self.config / "skills"
        return self.write(root / name / "SKILL.md", text)

    def manifest(self, plugins):
        return self.write(self.config / "plugins" / "installed_plugins.json", {"plugins": plugins})

    def plugin_root(self, name, plugin_json=None, version="1.0"):
        """Create an install root in the plugin cache (marketplace `mk`) and return it."""
        root = self.config / "plugins" / "cache" / "mk" / name / version
        self.write(root / ".claude-plugin" / "plugin.json", {"name": name, **(plugin_json or {})})
        return root

    def run(self):
        import references

        return references.run(self.config, self.project)

    def extract(self):
        import references

        problems = []
        pointers = references.extract_pointers(self.config, self.project, problems)
        return pointers, problems


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = Tree(tmp_path)
    monkeypatch.setenv("HOME", str(built.home))
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    return built
