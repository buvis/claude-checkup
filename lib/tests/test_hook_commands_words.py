"""Tests for how the hook command reader splits words, command strings, addresses and quotes."""

import pytest

from hook_commands import command_targets, exec_targets

U = "compound command or unrecognized launcher"
UNEXPANDED = "single-quoted variable is not expanded"
NO_SHELL = "no shell expands ~ or $HOME in exec form"


@pytest.mark.parametrize("prefix", ["$HOME", "${HOME}", "~"])
@pytest.mark.parametrize("shell", ["bash", "sh", "zsh"])
@pytest.mark.parametrize("flag", ["-c", "-lc"])
@pytest.mark.parametrize("tail", [".claude/hooks/x.sh", "bin/y.py"])
def test_home_in_a_command_string_is_expanded_by_that_shell(prefix, shell, flag, tail):
    path = f"{prefix}/{tail}"
    assert exec_targets(shell, [flag, path]) == {shell: U, path: U}
    assert exec_targets("timeout", ["5", shell, flag, path]) == {path: U}


@pytest.mark.parametrize("path", ["$HOME/x.sh", "${HOME}/y.py", "~/a.sh"])
def test_home_outside_the_command_string_is_not_expanded(path):
    assert exec_targets("bash", [path]) == {path: NO_SHELL}
    assert exec_targets("bash", ["-c", "true", path]) == {"bash": U, path: NO_SHELL}
    assert exec_targets("bash", ["-c", "$HOME/in.sh", path]) == {
        "bash": U,
        "$HOME/in.sh": U,
        path: NO_SHELL,
    }
    # The -c of a program that is no shell is an ordinary option.
    assert exec_targets("grep", ["-c", path]) == {path: NO_SHELL}
    assert exec_targets("wc", ["-c", path]) == {path: NO_SHELL}


@pytest.mark.parametrize("options", [["-l"], ["-o", "pipefail"], ["-e", "-o", "pipefail"]])
@pytest.mark.parametrize(("shell", "path"), [("bash", "/opt/a.sh"), ("zsh", "$HOME/hooks/b.py")])
def test_command_string_is_found_behind_other_shell_options(options, shell, path):
    assert exec_targets(shell, [*options, "-c", f"{path} --quiet"]) == {shell: U, path: U}


@pytest.mark.parametrize("shell", ["/bin/bash", "/bin/sh", "/usr/bin/zsh"])
@pytest.mark.parametrize("path", ["$HOME/x.sh", "~/hooks/y.py"])
def test_command_string_of_a_shell_given_by_its_path_is_expanded(shell, path):
    assert exec_targets(shell, ["-c", path])[path] == U
    assert exec_targets(shell, [path])[path] == NO_SHELL


@pytest.mark.parametrize(
    "path",
    [
        "/tmp/My Scripts/a.sh",
        "/srv/Our Own Hooks/b.py",
        "$HOME/My Scripts/c.mjs",
        "/tmp/R&D/a.sh",
        "/tmp/Old (1)/b.py",
        "/srv/x;y/c.sh",
    ],
)
@pytest.mark.parametrize(
    "command",
    [
        'bash "{}" > /dev/null',
        'bash "{}" && true',
        'bash "{}" || true',
        'bash "{}"; true',
        'uv run "{}"',
        '"{}" && true',
    ],
)
def test_quoted_path_with_spaces_is_one_target_behind_any_command(command, path):
    assert command_targets(command.format(path)) == {path: U}


@pytest.mark.parametrize(
    "path", ["/tmp/My Scripts/a.sh", "/srv/Our Own Hooks/b.py", "/tmp/R&D/a.sh", "/tmp/Old (1)/b.py"]
)
@pytest.mark.parametrize(
    "command",
    ["bash '{}' && true", "bash '{}' > /dev/null", "bash '{}'; true", "uv run '{}'", "'{}' && true"],
)
def test_single_quoted_path_is_one_target_behind_any_command(command, path):
    assert command_targets(command.format(path)) == {path: U}


def test_every_quoted_path_with_spaces_is_kept_whole():
    command = 'bash "/tmp/My Scripts/a.sh" && python3 "/srv/Our Hooks/b.py"; ~/"My Hooks"/c.sh'
    assert command_targets(command) == {
        "/tmp/My Scripts/a.sh": U,
        "/srv/Our Hooks/b.py": U,
        "~/My Hooks/c.sh": U,
    }


@pytest.mark.parametrize(("first", "second"), [("/opt/a.sh", "/opt/b.sh"), ("/srv/w.py", "/x/z.js")])
def test_text_behind_a_quoted_path_is_still_cut(first, second):
    assert command_targets(f'uv run "{first} SECRET {second}"') == {first: U}
    # Unquoted, the same text is separate words.
    assert command_targets(f"uv run {first} SECRET {second}") == {first: U, second: U}


@pytest.mark.parametrize("folder", ["/srv/dev/local/My Scripts", "/srv/projects/one/memory/My Scripts"])
def test_excluded_path_with_spaces_is_dropped_unless_asked_for(folder):
    command = f'bash "{folder}/a.sh" && bash "/tmp/My Scripts/b.sh"'
    kept = {"/tmp/My Scripts/b.sh": U}
    assert command_targets(command) == kept
    assert command_targets(command, skip_excluded=False) == {**kept, f"{folder}/a.sh": U}


@pytest.mark.parametrize(
    ("shell", "script", "paths"),
    [
        ("bash", "/opt/risky.sh --quiet", ["/opt/risky.sh"]),
        ("sh", "/x/ghost.sh; echo done", ["/x/ghost.sh"]),
        ("zsh", "/srv/w.py --out /tmp/log", ["/srv/w.py"]),
        ("bash", "/opt/a.sh -v && /srv/b.py || true", ["/opt/a.sh", "/srv/b.py"]),
        ("bash", "echo done", []),
        ("sh", "cat /opt/a.sh.txt", []),
    ],
)
def test_command_string_is_searched_whatever_its_last_characters_are(shell, script, paths):
    found = dict.fromkeys(paths, U)
    assert exec_targets(shell, ["-c", script]) == {shell: U, **found}
    # The equal shell form gives the same scripts; it may or may not name the shell too.
    from_shell = command_targets(f'{shell} -c "{script}"')
    assert {target: reason for target, reason in from_shell.items() if target != shell} == found


@pytest.mark.parametrize("hidden", ["/srv/dev/local/a.sh", "/srv/projects/one/memory/b.py"])
@pytest.mark.parametrize("script", ["/opt/w.sh && bash {}", "bash {}; /opt/w.sh"])
def test_excluded_path_in_a_command_string_hides_only_itself(hidden, script):
    args = ["-c", script.format(hidden)]
    kept = {"bash": U, "/opt/w.sh": U}
    assert exec_targets("bash", args) == kept
    assert exec_targets("bash", args, skip_excluded=False) == {**kept, hidden: U}


@pytest.mark.parametrize("path", ["/tmp/My Scripts/a.sh", "/srv/Our Own Hooks/b.py"])
@pytest.mark.parametrize("script", ['bash "{}" --quiet', "bash '{}' --quiet", 'cd /opt && "{}"'])
def test_quoted_path_with_spaces_in_a_command_string_is_whole(path, script):
    assert exec_targets("bash", ["-c", script.format(path)]) == {"bash": U, path: U}


@pytest.mark.parametrize("path", ["/opt/a.sh", "/srv/b.py"])
@pytest.mark.parametrize("comment", ["# don't stop", '# 5" wide'])
def test_open_quote_never_hides_a_script(path, comment):
    assert command_targets(f"bash {path} {comment}") == {path: U}
    assert exec_targets("bash", ["-c", f"{path} {comment}"]) == {"bash": U, path: U}


@pytest.mark.parametrize("path", ["/opt/a.py", "/srv/b.sh"])
def test_argument_that_is_no_command_string_needs_a_script_suffix_at_its_end(path):
    assert exec_targets("uv", ["run", f"{path} --quiet"]) == {}
    assert exec_targets("uv", ["run", path]) == {path: U}


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/a;/ghost.sh",
        "https://example.com/dl(1)/i.sh",
        "http://example.org/get?a=1&/b/run.py",
        "https://example.com/x|/y/z.sh",
    ],
)
@pytest.mark.parametrize("program", ["curl", "bash"])
def test_quoted_web_address_holds_no_target(url, program):
    assert command_targets(f'{program} "{url}"') == {}
    assert exec_targets(program, [url]) == {}
    assert exec_targets("bash", ["-c", f'{program} "{url}"']) == {"bash": U}
    # A script beside the address is still found.
    assert command_targets(f'{program} "{url}"; /opt/a.sh') == {"/opt/a.sh": U}


@pytest.mark.parametrize("separator", [";", "&&", "||", "|"])
@pytest.mark.parametrize("path", ["/a/next.sh", "/srv/other.py"])
def test_unquoted_separator_ends_a_web_address(separator, path):
    command = f"curl https://example.com/i.sh{separator}{path}"
    assert command_targets(command) == {path: U}
    assert exec_targets("bash", ["-c", command]) == {"bash": U, path: U}


@pytest.mark.parametrize("path", ["/opt/a.sh", "./a.sh", "/srv/hooks/b.py"])
@pytest.mark.parametrize("rest", ["--token=SECRET.sh", "SECRET/c.sh"])
@pytest.mark.parametrize("separator", ["&&", "||", ";"])
def test_compound_program_word_gives_only_its_path(path, rest, separator):
    assert command_targets(f'"{path} {rest}" {separator} true') == {path: U}


@pytest.mark.parametrize(
    ("command", "paths"),
    [
        ("/a/x.sh&&/a/y.sh||/a/z.sh", ["/a/x.sh", "/a/y.sh", "/a/z.sh"]),
        ("/opt/p.py;/srv/q.sh|/x/r.js", ["/opt/p.py", "/srv/q.sh", "/x/r.js"]),
    ],
)
def test_unquoted_separator_glued_to_a_program_starts_a_new_command(command, paths):
    assert command_targets(command) == dict.fromkeys(paths, U)


@pytest.mark.parametrize(
    "home", ["$HOME", "${HOME}", "$CLAUDE_PROJECT_DIR", "${CLAUDE_PROJECT_DIR}", "$CLAUDE_CONFIG_DIR"]
)
@pytest.mark.parametrize("tail", ["hooks/a.sh", "bin/b.py"])
def test_single_quote_reason_belongs_to_the_word_with_the_quotes(home, tail):
    path = f"{home}/{tail}"
    folder, name = tail.split("/")
    assert command_targets(f"bash '{path}'") == {path: UNEXPANDED}
    assert command_targets(f'bash "{path}"') == {path: None}
    assert command_targets(f"bash \"{path}\" '{home}'") == {path: None}
    assert command_targets(f"bash '{path}' \"{home}\"") == {path: UNEXPANDED}
    assert command_targets(f"bash '{home}'/{tail}") == {path: UNEXPANDED}
    assert command_targets(f"bash \"{home}\"/'{folder}'/{name}") == {path: None}


@pytest.mark.parametrize("command", ['ssh host "{}"', '"{}" && true'])
@pytest.mark.parametrize(
    "text",
    ["/usr/bin/env TOKEN=hunter2 /opt/a.sh", "/usr/bin/python3 /opt/a.sh", "/usr/bin/python3 ~/hooks/a.sh"],
)
def test_quoted_command_text_gives_its_script_and_not_the_text(command, text):
    assert command_targets(command.format(text)) == {text.split()[-1]: U}


@pytest.mark.parametrize(
    "start", ["$HOME/", "${HOME}/", "$CLAUDE_PROJECT_DIR/", "${CLAUDE_CONFIG_DIR}/", "./", "../"]
)
def test_known_variable_or_dot_path_behind_a_space_starts_a_new_path(start):
    assert command_targets(f'ssh host "/usr/bin/python3 {start}hooks/a.sh"') == {f"{start}hooks/a.sh": U}


@pytest.mark.parametrize("operator", [" && ", " || ", " | ", " ; ", "; ", "| ", " ;", "&&"])
def test_operator_beside_a_space_makes_quoted_text_a_command(operator):
    assert command_targets(f'ssh host "/usr/bin/true{operator}bash run.sh"') == {"run.sh": U}


@pytest.mark.parametrize(
    "path", ["/tmp/My Scripts/a.sh", "/tmp/My $PROJ/a.sh", "/tmp/R & D/a.sh", "/tmp/My .hidden/a.sh"]
)
def test_quoted_path_with_a_space_before_a_name_or_variable_is_whole(path):
    assert command_targets(f'uv run "{path}"') == {path: U}


@pytest.mark.parametrize(
    ("command", "program"),
    [
        ("X=$(pwd) /opt/hooks/notify", "/opt/hooks/notify"),
        ("X=`pwd` Y=$(id) /opt/hooks/notify", "/opt/hooks/notify"),
        ("\n/opt/hooks/run && true", "/opt/hooks/run"),
        ("FOO=bar X=$(pwd) /opt/hooks/notify", "/opt/hooks/notify"),
        ("env X=$(pwd) /opt/hooks/notify", "/opt/hooks/notify"),
        ("X=$(dirname $(pwd)) /opt/hooks/notify", "/opt/hooks/notify"),
    ],
)
def test_first_program_is_found_behind_substitutions_and_newlines(command, program):
    assert command_targets(command) == {program: U}


@pytest.mark.parametrize(
    "command",
    ["X=$(pwd); /opt/hooks/notify", "X=$(pwd)\n/opt/hooks/notify", "$(pwd)/tool x", "true && /opt/hooks/notify"],
)
def test_second_command_or_substituted_path_is_no_first_program(command):
    assert command_targets(command) == {}
