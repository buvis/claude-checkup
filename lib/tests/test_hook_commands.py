"""Tests for the shared hook command reader: exclusions, shell-form and exec-form targets."""

import pytest

from hook_commands import command_targets, exec_targets, is_excluded

UNEXPANDED = "single-quoted variable is not expanded"
NO_SHELL = "no shell expands ~ or $HOME in exec form"
UNRECOGNIZED = "compound command or unrecognized launcher"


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


@pytest.mark.parametrize(
    "raw", ["/srv/repo/dev/local/b.py", "/opt/MEMORY.md", "projects/one/memory/notes.md"]
)
def test_dependency_keeps_the_normal_exclusions(raw):
    assert is_excluded(raw, dependency=True) is True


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
    assert command_targets("cat /opt/a.sh.txt") == {}
    assert exec_targets("cat", ["/opt/a.sh.txt"]) == {}


def test_finds_every_script_not_only_the_first():
    assert command_targets("bash /opt/a.sh && python3 /srv/b.py") == {
        "/opt/a.sh": UNRECOGNIZED,
        "/srv/b.py": UNRECOGNIZED,
    }
    assert exec_targets("python3", ["/srv/b.py", "/opt/a.sh"]) == {
        "/srv/b.py": None,
        "/opt/a.sh": UNRECOGNIZED,
    }


@pytest.mark.parametrize("path", ["/opt/a.sh", "/srv/hooks/b.sh"])
def test_exec_command_itself_is_a_target(path):
    assert exec_targets(path, []) == {path: None}


def test_drops_excluded_scripts_and_keeps_lookalikes():
    assert command_targets("bash /srv/dev/local/a.sh") == {}
    assert command_targets("bash /srv/dev/locale/a.sh") == {"/srv/dev/locale/a.sh": None}
    assert exec_targets("bash", ["/srv/dev/local/a.sh"]) == {}
    assert exec_targets("bash", ["/srv/dev/locale/a.sh"]) == {"/srv/dev/locale/a.sh": None}


def test_drops_scripts_in_project_memory_and_keeps_lookalikes():
    kept = "/srv/projects/one/memories/a.sh"
    assert command_targets("bash /srv/projects/one/memory/a.sh") == {}
    assert command_targets(f"bash {kept}") == {kept: None}
    assert exec_targets("bash", ["/srv/projects/one/memory/a.sh"]) == {}
    assert exec_targets("bash", [kept]) == {kept: None}


def test_single_quotes_without_a_variable_leave_the_target_sure():
    assert command_targets("bash '/opt/a.sh'") == {"/opt/a.sh": None}


def test_tilde_is_not_expanded_in_exec_form():
    assert exec_targets("bash", ["~/a.sh"]) == {"~/a.sh": NO_SHELL}


@pytest.mark.parametrize(
    ("command", "path"),
    [("bash ./a.sh", "./a.sh"), ('bash "${HOME}/a.sh"', "${HOME}/a.sh")],
)
def test_target_keeps_its_prefix(command, path):
    targets = command_targets(command)
    assert "/a.sh" not in targets
    assert targets == {path: None}


@pytest.mark.parametrize("path", ["$HOME/a.sh", "$HOME/hooks/b.sh"])
def test_unexpanded_home_is_reported_with_its_reason(path):
    assert command_targets(f'bash "{path}"') == {path: None}
    assert command_targets(f"bash '{path}'") == {path: UNEXPANDED}
    assert exec_targets("bash", [path]) == {path: NO_SHELL}
