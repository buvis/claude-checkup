"""Tests for the skill inventory: personal skills, plugin cache layout, CLAUDE_CONFIG_DIR."""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pytest

import analyze


def _skill(skill_dir: Path, name: Optional[str] = None, description: Optional[str] = None) -> Path:
    """Create skill_dir/SKILL.md; frontmatter only holds the fields given."""
    fields = [("name", name), ("description", description)]
    lines = [f"{key}: {value}" for key, value in fields if value is not None]
    front = "\n".join(["---", *lines, "---", ""]) if lines else ""
    skill_dir.mkdir(parents=True)
    path = skill_dir / "SKILL.md"
    path.write_text(front + "# Body\n", encoding="utf-8")
    return path


def _cached(cfg: Path, marketplace: str, plugin: str, version: str, skill: str) -> Path:
    return cfg / "plugins" / "cache" / marketplace / plugin / version / "skills" / skill


def _manifest(cfg: Path, active: dict) -> None:
    """active: {"<plugin>@<marketplace>": "<version>"}."""
    plugins = {key: [{"version": version}] for key, version in active.items()}
    (cfg / "plugins").mkdir(parents=True, exist_ok=True)
    (cfg / "plugins" / "installed_plugins.json").write_text(json.dumps({"plugins": plugins}))


def test_empty_config_dir_yields_empty_inventory(tmp_path):
    assert analyze.load_skill_inventory(tmp_path) == {}


def test_personal_skills_are_keyed_by_frontmatter_name_and_nameless_ones_skipped(tmp_path):
    skills = tmp_path / "skills"
    _skill(skills / "dir-one", name="alpha", description="First personal")
    _skill(skills / "dir-two", name="beta", description="Second personal")
    _skill(skills / "no-front")
    _skill(skills / "no-name", description="Has no name")
    _skill(skills / "empty-name", name="", description="Has an empty name")

    inventory = analyze.load_skill_inventory(tmp_path)

    assert set(inventory) == {"alpha", "beta"}
    assert inventory["alpha"].name == "alpha"
    assert inventory["alpha"].description == "First personal"
    assert inventory["beta"].name == "beta"
    assert inventory["beta"].description == "Second personal"


def test_plugin_skills_are_keyed_by_plugin_and_directory_name(tmp_path):
    _skill(_cached(tmp_path, "mkt-a", "tool", "1.0.0", "build"), name="other-name", description="Builds")
    _skill(_cached(tmp_path, "mkt-a", "tool", "1.0.0", "ship"), name="ship", description="Ships")
    _skill(_cached(tmp_path, "mkt-b", "kit", "3.2.1", "lint"), name="lint", description="Lints")
    _skill(tmp_path / "skills" / "mine", name="mine", description="Personal")
    _manifest(tmp_path, {"tool@mkt-a": "1.0.0", "kit@mkt-b": "3.2.1"})

    inventory = analyze.load_skill_inventory(tmp_path)

    assert set(inventory) == {"tool:build", "tool:ship", "kit:lint", "mine"}
    assert inventory["tool:build"].name == "tool:build"
    assert inventory["tool:build"].description == "Builds"
    assert inventory["kit:lint"].name == "kit:lint"
    assert inventory["kit:lint"].description == "Lints"


def test_only_the_manifest_version_is_inventoried(tmp_path):
    # The active version is neither the highest nor a unique prefix of the stale ones.
    for version in ("1.0.0", "1.0.1", "1.0.10"):
        _skill(_cached(tmp_path, "mkt", "tool", version, "shared"), description=f"from {version}")
        _skill(_cached(tmp_path, "mkt", "tool", version, f"only-{version}"))
    _manifest(tmp_path, {"tool@mkt": "1.0.1"})

    inventory = analyze.load_skill_inventory(tmp_path)

    assert set(inventory) == {"tool:shared", "tool:only-1.0.1"}
    assert inventory["tool:shared"].description == "from 1.0.1"


def test_plugin_absent_from_manifest_contributes_nothing(tmp_path):
    _skill(_cached(tmp_path, "mkt", "tool", "1.0.0", "kept"))
    _skill(_cached(tmp_path, "mkt", "tool-extra", "1.0.0", "ghost"))
    _skill(_cached(tmp_path, "mkt-other", "tool", "1.0.0", "foreign"))
    _manifest(tmp_path, {"tool@mkt": "1.0.0"})

    assert set(analyze.load_skill_inventory(tmp_path)) == {"tool:kept"}


@pytest.mark.parametrize("manifest", [None, {}], ids=["no-manifest", "empty-manifest"])
def test_cache_without_active_entries_yields_only_personal_skills(tmp_path, manifest):
    _skill(_cached(tmp_path, "mkt", "tool", "1.0.0", "build"), name="build")
    _skill(tmp_path / "skills" / "mine", name="mine")
    if manifest is not None:
        _manifest(tmp_path, manifest)

    assert set(analyze.load_skill_inventory(tmp_path)) == {"mine"}


def test_plugin_skill_without_frontmatter_or_name_is_still_inventoried(tmp_path):
    _skill(_cached(tmp_path, "mkt", "tool", "1.0.0", "bare"))
    _skill(_cached(tmp_path, "mkt", "tool", "1.0.0", "unnamed"), description="Only described")
    _skill(_cached(tmp_path, "mkt", "tool", "1.0.0", "undescribed"), name="undescribed")
    _manifest(tmp_path, {"tool@mkt": "1.0.0"})

    inventory = analyze.load_skill_inventory(tmp_path)

    assert set(inventory) == {"tool:bare", "tool:unnamed", "tool:undescribed"}
    assert inventory["tool:bare"].name == "tool:bare"
    assert inventory["tool:bare"].description == ""
    assert inventory["tool:unnamed"].description == "Only described"
    assert inventory["tool:undescribed"].description == ""


def test_plugin_skill_with_invalid_utf8_is_skipped_and_siblings_kept(tmp_path):
    _skill(_cached(tmp_path, "mkt", "tool", "1.0.0", "first"))
    broken = _skill(_cached(tmp_path, "mkt", "tool", "1.0.0", "garbled"), name="garbled")
    broken.write_bytes(b"---\nname: garbled\ndescription: \xff\xfe\n---\n")
    _skill(_cached(tmp_path, "mkt", "tool", "1.0.0", "last"))
    _manifest(tmp_path, {"tool@mkt": "1.0.0"})

    assert set(analyze.load_skill_inventory(tmp_path)) == {"tool:first", "tool:last"}


def test_invoked_plugin_skill_leaves_never_invoked(tmp_path):
    for skill in ("build", "ship"):
        _skill(_cached(tmp_path, "mkt", "tool", "1.0.0", skill), name=skill)
    _manifest(tmp_path, {"tool@mkt": "1.0.0"})
    call = {"type": "tool_use", "id": "t1", "name": "Skill", "input": {"skill": "tool:build"}}
    row = {
        "type": "assistant",
        "message": {"role": "assistant", "content": [call]},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    project = tmp_path / "projects" / "p"
    project.mkdir(parents=True)
    (project / "s.jsonl").write_text((json.dumps(row) + "\n") * 10, encoding="utf-8")

    result = analyze.analyze(tmp_path, tmp_path / "projects", days=30)

    assert result["skill_usage"]["never_invoked"] == ["tool:ship"]


def _config(root: Path, skill_name: str) -> Path:
    """A config dir with an empty projects folder and one distinctly named skill."""
    (root / "projects").mkdir(parents=True)
    _skill(root / "skills" / skill_name, name=skill_name, description="Marker")
    return root


def _run_main(monkeypatch, capsys, *args: str) -> str:
    monkeypatch.setattr(sys, "argv", ["analyze.py", *args])
    try:
        analyze.main()
    except SystemExit as exit_info:
        assert exit_info.code in (None, 0)
    return capsys.readouterr().out


@pytest.mark.parametrize("marker", ["env-marker-one", "env-marker-two"])
def test_main_reads_the_config_dir_named_by_claude_config_dir(tmp_path, monkeypatch, capsys, marker):
    # HOME is redirected so a run that ignores the variable never reads real data.
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    _config(tmp_path / "home" / ".claude", "home-marker")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(_config(tmp_path / "cfg", marker)))

    out = _run_main(monkeypatch, capsys)

    env_skill_reported = marker in out
    home_skill_reported = "home-marker" in out
    assert env_skill_reported
    assert not home_skill_reported


def test_explicit_claude_dir_wins_over_claude_config_dir(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(_config(tmp_path / "from-env", "env-marker")))
    explicit = _config(tmp_path / "from-flag", "flag-marker")

    out = _run_main(monkeypatch, capsys, "--claude-dir", str(explicit))

    flag_skill_reported = "flag-marker" in out
    env_skill_reported = "env-marker" in out
    assert flag_skill_reported
    assert not env_skill_reported
