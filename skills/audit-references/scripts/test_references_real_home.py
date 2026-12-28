"""Tests for a hook below ~/.claude while the audited config dir is elsewhere."""

import pytest

import references
from test_references_resolve import UNPRIVILEGED, _env, _rows, _status

DANGLING = ("dangling", "no file at the resolved path")
UNCHECKABLE = ("unverified", "the path cannot be checked")


def _home_prefixes(tree):
    return ("~", "$HOME", "${HOME}", str(tree.home))


def _resolve_hook(tree, target, config, **fields):
    return references.resolve(references.Pointer("hook-script", "src", 1, target), _env(tree, config=config, **fields))


def test_hook_in_the_real_home_is_not_dangling(tree, tmp_path):
    config = tmp_path / "cfg"
    tree.write(tree.home / ".claude" / "hooks" / "a.sh", "x")
    commands = [{"command": f"~/.claude/hooks/{name}.sh"} for name in ("a", "b")]
    tree.write(config / "settings.json", {"hooks": {"Stop": [{"hooks": commands}]}})

    for prefix in _home_prefixes(tree):
        assert _resolve_hook(tree, f"{prefix}/.claude/hooks/a.sh", config) == ("ok", "")
    assert _rows(references.run(config, tree.project)) == [("HIGH", "dangling hook-script: ~/.claude/hooks/b.sh")]


def test_hook_missing_from_the_real_home_is_looked_up_in_the_config_dir(tree, tmp_path):
    config = tmp_path / "cfg"
    tree.write(config / "hooks" / "a.sh", "x")
    tree.write(config / "tool" / "b.sh", "x")
    # a file where the target needs a folder: "not a directory" also counts as missing
    tree.write(tree.home / ".claude" / "tool", "x")

    for prefix in _home_prefixes(tree):
        assert _resolve_hook(tree, f"{prefix}/.claude/hooks/a.sh", config) == ("ok", "")
        assert _resolve_hook(tree, f"{prefix}/.claude/tool/b.sh", config) == ("ok", "")
        # missing in both, also when the same name exists at another position
        assert _resolve_hook(tree, f"{prefix}/.claude/a.sh", config) == DANGLING
        assert _resolve_hook(tree, f"{prefix}/.claude/hooks/a.sh", tmp_path / "other") == DANGLING


@pytest.mark.parametrize(
    ("target", "present"),
    [
        ("$CLAUDE_CONFIG_DIR/a.sh", "home/.claude/a.sh"),
        ("${CLAUDE_CONFIG_DIR}/a.sh", "home/.claude/a.sh"),
        ("${CLAUDE_PROJECT_DIR}/.claude/a.sh", "cfg/a.sh"),
        ("~/.claude-old/a.sh", "cfg/a.sh"),
        ("~/x/.claude/a.sh", "cfg/a.sh"),
        ("~/.claude/../x/a.sh", "x/a.sh"),
    ],
)
def test_hook_outside_the_home_claude_dir_has_one_location(tree, tmp_path, target, present):
    config = tmp_path / "cfg"
    config.mkdir()  # so that cfg/../x/a.sh can be reached
    tree.write(tmp_path / present, "x")

    # the project is the home, so that the project target also expands below ~/.claude
    assert _resolve_hook(tree, target, config, project_dir=tree.home) == DANGLING


@pytest.mark.parametrize("name", ["*.sh", "$X/a.sh"])
def test_hook_with_a_pattern_or_unknown_variable_below_home_claude_is_unverified(tree, tmp_path, name):
    config = tmp_path / "cfg"
    # files with the literal names, so that a plain lookup would find them
    tree.write(tree.home / ".claude" / name, "x")
    tree.write(config / name, "x")

    expected = ("unverified", "the path holds a variable, a pattern or an escape")
    assert _resolve_hook(tree, f"~/.claude/{name}", config) == expected


def test_hook_lookup_stops_at_the_first_path_that_cannot_be_checked(tree, tmp_path):
    home, config = tree.home / ".claude", tmp_path / "cfg"
    tree.write(config / "home-loop.sh", "x")
    tree.write(home / "config-loop.sh", "x")
    for loop in (home / "home-loop.sh", config / "config-loop.sh", config / "only-config-loop.sh"):
        loop.symlink_to(loop)

    assert _resolve_hook(tree, "~/.claude/home-loop.sh", config) == UNCHECKABLE
    assert _resolve_hook(tree, "~/.claude/config-loop.sh", config) == ("ok", "")
    assert _resolve_hook(tree, "~/.claude/only-config-loop.sh", config) == UNCHECKABLE
    assert _resolve_hook(tree, "~/.claude/a\0b.sh", config) == UNCHECKABLE


@UNPRIVILEGED
def test_hook_in_a_locked_real_home_folder_is_unverified(tree, tmp_path):
    config, locked = tmp_path / "cfg", tree.home / ".claude" / "locked"
    tree.write(locked / "a.sh", "x")
    tree.write(config / "locked" / "a.sh", "x")
    locked.chmod(0)
    try:
        result = _resolve_hook(tree, "~/.claude/locked/a.sh", config)
    finally:
        locked.chmod(0o755)

    assert result == UNCHECKABLE


def test_broken_symlink_in_the_real_home_is_dangling(tree, tmp_path):
    link = tree.home / ".claude" / "link.sh"
    tree.write(link.parent / "other.sh", "x")
    link.symlink_to(tmp_path / "gone.sh")

    assert _resolve_hook(tree, "~/.claude/link.sh", tmp_path / "cfg") == DANGLING


def test_skill_dependency_below_home_claude_is_only_looked_up_in_the_config_dir(tree, tmp_path):
    env = _env(tree, config=tmp_path / "cfg")
    tree.write(tree.home / ".claude" / "a.md", "x")
    tree.write(tmp_path / "cfg" / "b.md", "x")

    for prefix in _home_prefixes(tree):
        assert _status(env, "skill-dependency", f"{prefix}/.claude/a.md", base=tmp_path) == "dangling"
        assert _status(env, "skill-dependency", f"{prefix}/.claude/b.md", base=tmp_path) == "ok"
