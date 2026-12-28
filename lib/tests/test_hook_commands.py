"""Tests for the shared hook command reader: exclusions, shell-form and exec-form targets."""

import pytest

from hook_commands import command_targets, exec_targets, is_excluded

UNEXPANDED = "single-quoted variable is not expanded"
NO_SHELL = "no shell expands ~ or $HOME in exec form"


@pytest.mark.parametrize(
    "raw",
    [
        "dev/local/a.sh",
        "/srv/repo/dev/local/b.py",
        "projects/one/memory/notes.md",
        "~/.claude/projects/two/memory/facts.md",
        "MEMORY.md",
        "/opt/MEMORY.md",
    ],
)
def test_excludes_private_paths(raw):
    assert is_excluded(raw) is True


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "/opt/a.sh",
        "/srv/repo/dev/locale/a.sh",
        "projects/one/memories/notes.md",
        "/opt/MEMORY.md.sh",
        "/opt/MY-MEMORY.md",
    ],
)
def test_keeps_paths_that_only_resemble_private_ones(raw):
    assert is_excluded(raw) is False


def test_excludes_relative_memory_path_only_for_a_dependency():
    assert is_excluded("memory/notes.md") is False
    assert is_excluded("memory/notes.md", dependency=True) is True
    assert is_excluded("/opt/memory/notes.md", dependency=True) is False
    assert is_excluded("memory-old/notes.md", dependency=True) is False


@pytest.mark.parametrize("path", ["/opt/a.sh", "/srv/hooks/b.sh"])
def test_launched_script_is_a_sure_target_in_both_forms(path):
    assert command_targets(f"bash {path}") == {path: None}
    assert exec_targets("bash", [path]) == {path: None}


def test_command_without_a_script_has_no_targets():
    assert command_targets("") == {}
    assert command_targets("echo hello") == {}
    assert exec_targets("echo", []) == {}
    assert exec_targets("echo", ["hello"]) == {}


def test_script_suffix_inside_a_longer_name_is_not_a_target():
    assert "/opt/a.sh" not in command_targets("cat /opt/a.sh.txt")
    assert "/opt/a.sh" not in exec_targets("cat", ["/opt/a.sh.txt"])


def test_finds_every_script_not_only_the_first():
    assert set(command_targets("bash /opt/a.sh && python3 /srv/b.py")) == {
        "/opt/a.sh",
        "/srv/b.py",
    }
    assert set(exec_targets("python3", ["/srv/b.py", "/opt/a.sh"])) == {"/srv/b.py", "/opt/a.sh"}


def test_drops_excluded_scripts_and_keeps_lookalikes():
    assert command_targets("bash /srv/dev/local/a.sh") == {}
    assert command_targets("bash /srv/dev/locale/a.sh") == {"/srv/dev/locale/a.sh": None}
    assert exec_targets("bash", ["/srv/dev/local/a.sh"]) == {}
    assert exec_targets("bash", ["/srv/dev/locale/a.sh"]) == {"/srv/dev/locale/a.sh": None}


@pytest.mark.parametrize("path", ["$HOME/a.sh", "$HOME/hooks/b.sh"])
def test_unexpanded_home_is_reported_with_its_reason(path):
    assert command_targets(f'bash "{path}"') == {path: None}
    assert command_targets(f"bash '{path}'") == {path: UNEXPANDED}
    assert exec_targets("bash", [path]) == {path: NO_SHELL}
