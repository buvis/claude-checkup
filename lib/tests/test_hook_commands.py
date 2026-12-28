"""Tests for the shared hook command reader: exclusions, shell-form and exec-form targets."""

from pathlib import Path

import pytest

import hook_commands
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


def test_reasons_are_public_with_their_exact_text():
    assert hook_commands.UNEXPANDED == UNEXPANDED
    assert hook_commands.NO_SHELL == NO_SHELL


@pytest.mark.parametrize("marker", ["LEAKONE", "leak-two"])
def test_target_holds_no_text_behind_the_path(marker):
    assert exec_targets("bash", [f"/opt/a.sh --token={marker}"]) == {"/opt/a.sh": UNRECOGNIZED}
    assert exec_targets("python3", ["/opt/w.py", f"/opt/a.sh {marker} /opt/b.sh"]) == {
        "/opt/w.py": None,
        "/opt/a.sh": UNRECOGNIZED,
    }
    assert command_targets(f"curl -fsSL u:{marker}@host/i.sh | bash") == {}
    assert command_targets('bash "/x/My Scripts/a.sh"') == {"/x/My Scripts/a.sh": None}
    assert exec_targets("bash", ["/x/My Scripts/a.sh"]) == {"/x/My Scripts/a.sh": None}


@pytest.mark.parametrize("suffix", ["sh", "bash", "py", "mjs", "js", "cjs", "ts"])
def test_launched_word_ends_at_its_script_suffix(suffix):
    path = f"/opt/a.{suffix}"
    word = f"{path} LEAK /opt/b.sh"
    assert command_targets(f'bash "{word}"') == {path: UNRECOGNIZED}
    assert exec_targets("bash", [word]) == {path: UNRECOGNIZED}


@pytest.mark.parametrize("args", [["5", "bash", "-c"], ["5", "/bin/sh", "-lc"]])
def test_wrapped_shell_command_string_yields_every_script(args):
    targets = exec_targets("timeout", [*args, "/opt/a.sh && /opt/b.sh"])
    assert targets == {"/opt/a.sh": UNRECOGNIZED, "/opt/b.sh": UNRECOGNIZED}


def test_command_string_still_yields_every_script_in_it():
    assert exec_targets("bash", ["-c", "/opt/a.sh LEAK /opt/b.sh"]) == {
        "bash": UNRECOGNIZED,
        "/opt/a.sh": UNRECOGNIZED,
        "/opt/b.sh": UNRECOGNIZED,
    }


def test_program_word_is_cut_like_a_script_word():
    assert command_targets('"/opt/a.sh --token=LEAK"') == {"/opt/a.sh": UNRECOGNIZED}
    assert command_targets('"/opt/a.sh --token=LEAK" && echo ok') == {"/opt/a.sh": UNRECOGNIZED}
    assert exec_targets("/opt/a.sh --token=LEAK", []) == {"/opt/a.sh": UNRECOGNIZED}


@pytest.mark.parametrize("create", [True, False], ids=["existing", "missing"])
def test_cut_path_is_not_sure(tmp_path, create):
    script = tmp_path / "OneDrive - Acme" / "hooks" / "a.sh"
    if create:
        script.parent.mkdir(parents=True)
        script.write_text("#!/bin/sh\n")
    cut = {str(tmp_path / "OneDrive"): UNRECOGNIZED}
    assert command_targets(f'bash "{script}"') == cut
    assert exec_targets("bash", [str(script)]) == cut
    assert exec_targets("python3", ["/opt/w.py", str(script)]) == {"/opt/w.py": None, **cut}


def test_shell_reasons_win_over_the_cut_reason():
    word = "$HOME/OneDrive - Acme/a.sh"
    assert command_targets(f'bash "{word}"') == {"$HOME/OneDrive": UNRECOGNIZED}
    assert command_targets(f"bash '{word}'") == {"$HOME/OneDrive": UNEXPANDED}
    assert exec_targets("bash", [word]) == {"$HOME/OneDrive": NO_SHELL}
    assert exec_targets("bash", ["~/b.sh --token=LEAK"]) == {"~/b.sh": NO_SHELL}


def test_drops_a_launched_word_whose_cut_has_no_slash():
    assert command_targets('bash "a.sh --dir=/opt/x"') == {}
    assert exec_targets("bash", ["a.sh --dir=/opt/x"]) == {}
    assert command_targets('bash "./a.sh --dir=/opt/x"') == {"./a.sh": UNRECOGNIZED}
    assert exec_targets("bash", ["./a.sh --dir=/opt/x"]) == {"./a.sh": UNRECOGNIZED}


def test_drops_addresses_and_keeps_paths_with_an_at_sign_further_on():
    assert command_targets("bash u:LEAK@host/i.sh") == {}
    assert exec_targets("bash", ["u:LEAK@host/i.sh"]) == {}
    for path in ("/srv/u@host/i.sh", "./u@host/i.sh"):
        assert command_targets(f"bash {path}") == {path: None}
        assert exec_targets("bash", [path]) == {path: None}


@pytest.mark.parametrize("path", ["/srv/dev/local/a.sh", "/srv/projects/one/memory/b.sh"])
def test_skip_excluded_false_keeps_private_scripts(path):
    assert command_targets(f"bash {path}", skip_excluded=False) == {path: None}
    assert exec_targets("bash", [path], skip_excluded=False) == {path: None}

    compound = f"bash /opt/w.sh && bash {path}"
    kept = {"/opt/w.sh": UNRECOGNIZED}
    assert command_targets(compound) == kept
    assert command_targets(compound, skip_excluded=False) == {**kept, path: UNRECOGNIZED}

    args = ["/opt/w.py", path]
    assert exec_targets("python3", args) == {"/opt/w.py": None}
    assert exec_targets("python3", args, skip_excluded=False) == {
        "/opt/w.py": None,
        path: UNRECOGNIZED,
    }

    script = ["-c", f"cd /opt && bash {path}"]
    shell = {"bash": UNRECOGNIZED}
    assert exec_targets("bash", script) == shell
    assert exec_targets("bash", script, skip_excluded=False) == {**shell, path: UNRECOGNIZED}


def test_exclusion_reads_the_word_before_the_cut():
    word = "/opt/a.sh --out=/srv/dev/local/x"
    assert exec_targets("bash", [word]) == {}
    assert exec_targets("bash", [word], skip_excluded=False) == {"/opt/a.sh": UNRECOGNIZED}
    assert command_targets(f'bash "{word}"') == {}
    assert command_targets(f'bash "{word}"', skip_excluded=False) == {"/opt/a.sh": UNRECOGNIZED}


@pytest.mark.parametrize("tail", ["SECRET", "-t SECRET", "42", "hunter2 /opt/b.sh"])
def test_cuts_any_text_behind_a_script(tail):
    assert exec_targets("bash", [f"/opt/a.sh {tail}"]) == {"/opt/a.sh": UNRECOGNIZED}
    assert command_targets(f'bash "/opt/a.sh {tail}"') == {"/opt/a.sh": UNRECOGNIZED}


@pytest.mark.parametrize("gap", ["\t", "\n", "  "], ids=["tab", "newline", "two-spaces"])
def test_any_whitespace_ends_the_path(gap):
    word = f"/opt/a.sh{gap}--token=SECRET"
    assert exec_targets("bash", [word]) == {"/opt/a.sh": UNRECOGNIZED}
    assert command_targets(f'bash "{word}"') == {"/opt/a.sh": UNRECOGNIZED}


def test_cuts_options_behind_a_program_without_a_suffix():
    cut = {"/opt/run": UNRECOGNIZED}
    assert exec_targets("/opt/run --token=SECRET", []) == cut
    assert exec_targets("bash", ["/opt/run --token=SECRET"]) == cut
    assert command_targets('"/opt/run --token=SECRET" && echo ok') == cut


@pytest.mark.parametrize("address", ["bob:SECRET@host/i.sh", "SECRET@host/i.sh"])
def test_drops_an_address_with_any_user_part(address):
    assert command_targets(f"bash {address}") == {}
    assert exec_targets("bash", [address]) == {}


def test_drops_an_address_in_later_args_and_command_strings():
    assert exec_targets("python3", ["/opt/w.py", "u:SECRET@host/i.sh"]) == {"/opt/w.py": None}
    script = "curl u:SECRET@host/i.sh | bash; bash /opt/a.sh"
    assert exec_targets("bash", ["-c", script]) == {
        "bash": UNRECOGNIZED,
        "/opt/a.sh": UNRECOGNIZED,
    }


def test_drops_an_address_that_is_the_program_of_a_compound_command():
    assert command_targets("u:SECRET@host/run && echo ok") == {}
    assert command_targets("/srv/u@host/run && echo ok") == {"/srv/u@host/run": UNRECOGNIZED}


def test_skip_excluded_covers_a_compound_program_without_a_suffix():
    command = "/srv/dev/local/run && echo ok"
    assert command_targets(command) == {}
    assert command_targets(command, skip_excluded=False) == {"/srv/dev/local/run": UNRECOGNIZED}


@pytest.mark.parametrize("path", ["/opt/a.shared/run.sh", "/opt/my.tsx", "/opt/x.python/tool"])
def test_suffix_without_whitespace_behind_it_does_not_cut(path):
    assert command_targets(f"bash {path}") == {path: None}
    assert exec_targets("bash", [path]) == {path: None}


@pytest.mark.parametrize("name", ["alice", "bob"])
@pytest.mark.parametrize("prefix", ["~", "$HOME", "${HOME}", "absolute"])
def test_script_paths_look_in_the_real_home_first(tmp_path, monkeypatch, name, prefix):
    home, config = tmp_path / name, tmp_path / f"{name}-config"
    monkeypatch.setenv("HOME", str(home))
    start = str(home) if prefix == "absolute" else prefix
    real = home / ".claude"

    for tail in ("hooks/a.sh", "b.py", "skills/x/scripts/a.sh"):
        target = f"{start}/.claude/{tail}"
        pair = (real / tail, config / tail)
        assert hook_commands.script_paths(target, config, None) == pair
        assert hook_commands.script_paths(target, config, tmp_path / "project") == pair
        assert hook_commands.script_paths(target, real, None) == (real / tail,)
        # A script that exists in the real home does not hide the config path.
        (real / tail).parent.mkdir(parents=True, exist_ok=True)
        (real / tail).write_text("#!/bin/sh\n")
        assert hook_commands.script_paths(target, config, None) == pair
    assert hook_commands.script_paths(f"{start}/.claude", config, None) == (real, config)

    for tail in (".claude-old/a.sh", ".claude.json", "work/.claude/a.sh", "a.sh", ".claude/../a.sh"):
        assert hook_commands.script_paths(f"{start}/{tail}", config, None) == (home / tail,)


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        ("$CLAUDE_CONFIG_DIR/a.sh", "{config}/a.sh"),
        ("${CLAUDE_CONFIG_DIR}/hooks/b.py", "{config}/hooks/b.py"),
        ("$CLAUDE_PROJECT_DIR/.claude/a.sh", "{project}/.claude/a.sh"),
        ("${CLAUDE_PROJECT_DIR}/b.py", "{project}/b.py"),
        ("~/a.sh", "{home}/a.sh"),
        ("/backup$HOME/a.sh", "/backup{home}/a.sh"),
        ("/backup${HOME}/b.py", "/backup{home}/b.py"),
        ("/backup$CLAUDE_CONFIG_DIR$CLAUDE_PROJECT_DIR/a.sh", "/backup{config}{project}/a.sh"),
        ("/opt/a.sh", "/opt/a.sh"),
        ("/opt/a.mjs", "/opt/a.mjs"),
        ("/opt/run", "/opt/run"),
        ("/opt/~/a.sh", "/opt/~/a.sh"),
        ("/opt/My Scripts/it's]}>.sh", "/opt/My Scripts/it's]}>.sh"),
    ],
)
@pytest.mark.parametrize("inside_home", [True, False])
def test_script_paths_expand_the_known_variables(
    tmp_path, monkeypatch, target, expected, inside_home
):
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    # Inside the real home, a target that names a variable still gives one path only.
    config = home / ".claude" / "profile" if inside_home else tmp_path / "config"
    project = home if inside_home else tmp_path / "project"
    for name, value in (("{config}", config), ("{project}", project), ("{home}", home)):
        expected = expected.replace(name, str(value))
    assert hook_commands.script_paths(target, config, project) == (Path(expected),)


@pytest.mark.parametrize(
    "target",
    [
        "",
        "a.sh",
        "hooks/a.sh",
        "./a.sh",
        "../a.sh",
        "~",
        "~bob/a.sh",
        "$OTHER/a.sh",
        "/opt/$OTHER/a.sh",
        "$HOME/.claude/${OTHER}/a.sh",
        "/opt/$other/a.sh",
        "/opt/${other}/a.sh",
        "/opt/$1/a.sh",
        "/opt/$(whoami)/a.sh",
        "$HOMEBREW/a.sh",
        "$HOME_OLD/a.sh",
        "$HOME2/a.sh",
        "$HOMEdir/a.sh",
        "$CLAUDE_CONFIG_DIRS/a.sh",
        "/opt/*.sh",
        "/opt/?.sh",
        "/opt/[ab].sh",
        "/opt/{a,b}.sh",
        "/opt/<name>.sh",
        '/opt/"a".sh',
        '"$HOME"/a.sh',
    ],
)
def test_script_paths_give_nothing_for_other_variables(tmp_path, monkeypatch, target):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("OTHER", "/opt/other")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", "/opt/other")
    config, project = tmp_path / "config", tmp_path / "project"
    assert hook_commands.script_paths(target, config, project) == ()

    for known in ("$CLAUDE_PROJECT_DIR/a.sh", "${CLAUDE_PROJECT_DIR}/a.sh"):
        assert hook_commands.script_paths(known, config, project) == (project / "a.sh",)
        assert hook_commands.script_paths(known, config, None) == ()
        assert hook_commands.script_paths(f"/backup{known}", config, None) == ()
        # The character check reads the expanded path, not the raw target.
        assert hook_commands.script_paths(known, config, tmp_path / "[client]") == ()
