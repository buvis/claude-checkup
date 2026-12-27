"""Tests for the cycle 1 review amendments: exec form, shell syntax, input validation and resolution."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import references

UNPARSEABLE = "audit input unparseable; results incomplete"
SCRIPT = Path(__file__).parent / "references.py"


def _verdicts(pointers):
    """(target, is_unverified) for every hook-script pointer, sorted."""
    assert {p.kind for p in pointers} <= {"hook-script"}
    return sorted((p.target, p.unverified is not None) for p in pointers)


def _hooks(tree, *entries):
    return tree.settings({"hooks": {"Stop": [{"hooks": list(entries)}]}})


def _exec(command, *args):
    return {"type": "command", "command": command, "args": list(args)}


def _rows(report):
    return [(f["severity"], f["title"]) for f in report["findings"]]


def _input_files(report):
    return [f["file"] for f in report["findings"] if f["title"] == UNPARSEABLE]


def _perms(*names):
    return {"permissions": {"allow": [f"Skill({name})" for name in names]}}


def _matchers(*matchers):
    return {"hooks": {"PreToolUse": [{"matcher": m, "hooks": []} for m in matchers]}}


def _deps(*lines):
    return "## Dependencies\n" + "".join(f"- {line}\n" for line in lines)


def _plug(tree, plugin_json=None):
    root = tree.plugin_root("plug", plugin_json)
    tree.manifest({"plug@mk": [{"installPath": str(root)}]})
    return root


# exec form


@pytest.mark.parametrize(
    ("command", "args", "expected"),
    [
        ("node", ["/gone.mjs"], [("/gone.mjs", False)]),
        ("python3", ["/a/b c;d|e.py"], [("/a/b c;d|e.py", False)]),
        ("/a/My Tools/run.sh", [], [("/a/My Tools/run.sh", False)]),
        ("/a/x;y|z", [], [("/a/x;y|z", False)]),
        ("/usr/bin/env", ["python3", "/gone/x.py"], [("/gone/x.py", False), ("/usr/bin/env", False)]),
        ("env", ["A=1", "node", "/gone/y.mjs"], [("/gone/y.mjs", False)]),
        ("ruff", ["check", "data.json"], []),
        ("ruff", [], []),
    ],
)
def test_exec_form_follows_the_plain_launch_rules_without_splitting(tree, command, args, expected):
    _hooks(tree, _exec(command, *args))

    pointers, problems = tree.extract()

    assert _verdicts(pointers) == expected
    assert problems == []


def test_exec_form_reports_other_script_args_as_unverified(tree):
    args = ["--x", "/a/My Dir/o.py", "$ROOT/my dir/p.sh", "--cfg=k=/a/c.mjs", "/a/data.json", "/a/n.shx"]
    _hooks(tree, _exec("/a/tool", *args))

    pointers, _ = tree.extract()

    assert _verdicts(pointers) == [
        ("$ROOT/my dir/p.sh", True),
        ("/a/My Dir/o.py", True),
        ("/a/c.mjs", True),
        ("/a/tool", False),
    ]


@pytest.mark.parametrize(
    "word",
    [
        "/opt/a.sh --password=EXAMPLEVALUE ; /opt/b.sh",
        "/opt/a.sh --password=EXAMPLEVALUE /opt/b.sh",
        "/opt/a.sh --password=EXAMPLEVALUE && /opt/b.sh",
        "/opt/a.sh\t--password=EXAMPLEVALUE /opt/b.sh",
        "/opt/a.sh token=EXAMPLEVALUE /opt/b.sh",
        "/opt/a.sh EXAMPLEVALUE /opt/b.sh",
    ],
)
def test_exec_form_shell_command_argument_is_split_and_never_a_pointer(tree, word):
    _hooks(tree, _exec("bash", "-c", word))

    pointers, _ = tree.extract()

    assert _verdicts(pointers) == [("/opt/a.sh", True), ("/opt/b.sh", True), ("bash", True)]


def test_exec_form_argument_with_shell_syntax_is_split_without_a_shell(tree):
    _hooks(tree, _exec("python3", "-u", "/opt/a.sh;/opt/b.sh"))

    pointers, _ = tree.extract()

    assert _verdicts(pointers) == [("/opt/a.sh", True), ("/opt/b.sh", True), ("python3", True)]


@pytest.mark.parametrize(
    ("command", "args", "target"),
    [
        ("~/h/a.sh", [], "~/h/a.sh"),
        ("$HOME/h/b.sh", [], "$HOME/h/b.sh"),
        ("python3", ["~/h/c.py"], "~/h/c.py"),
        ("node", ["$HOME/h/d.mjs"], "$HOME/h/d.mjs"),
    ],
)
def test_exec_form_home_shorthand_is_unverified_because_no_shell_expands_it(tree, command, args, target):
    tree.write(tree.home / "h" / Path(target).name, "x")
    _hooks(tree, _exec(command, *args))

    assert _rows(tree.run()) == [("INFO", f"could not verify hook-script: {target}")]


def test_exec_form_path_with_a_space_that_exists_has_no_finding(tree, tmp_path):
    present = tree.write(tmp_path / "My Tools" / "run.sh", "x")
    gone = str(tmp_path / "My Tools" / "gone.sh")
    _hooks(tree, _exec(str(present)), _exec(gone))

    assert _rows(tree.run()) == [("HIGH", f"dangling hook-script: {gone}")]


def test_shell_form_command_with_a_space_is_still_split(tree):
    tree.commands("/a/My Tools/run.sh")

    pointers, _ = tree.extract()

    targets = [p.target for p in pointers]
    assert "/a/My" in targets
    assert "/a/My Tools/run.sh" not in targets


@pytest.mark.parametrize("args", ["/a/y.py", {"a": "/a/y.py"}, 3])
def test_non_list_args_is_reported_and_the_command_read_as_shell_form(tree, args):
    path = _hooks(tree, {"command": "python3 /a/x.py", "args": args})

    pointers, problems = tree.extract()

    assert _verdicts(pointers) == [("/a/x.py", False)]
    assert [(f.title, f.file) for f in problems] == [(UNPARSEABLE, str(path))]


def test_non_string_arg_is_reported_and_skipped(tree):
    path = _hooks(tree, _exec("/a/tool", 3, "/a/y.py", None, "/a/z.sh"))

    pointers, problems = tree.extract()

    assert _verdicts(pointers) == [("/a/tool", False), ("/a/y.py", True), ("/a/z.sh", True)]
    assert [(f.title, f.file) for f in problems] == [(UNPARSEABLE, str(path))]


def test_exec_form_pointers_use_the_line_of_their_command(tree):
    tree.settings(
        '{"hooks": {"Stop": [{"hooks": [\n'
        '  {"command": "/a/tool",\n'
        '   "args": [\n'
        '     "/a/y.py",\n'
        '     "/a/z.sh"]},\n'
        '  {"command": "node",\n'
        '   "args": [\n'
        '     "/a/n.mjs"]}\n'
        "]}]}}\n"
    )

    pointers, _ = tree.extract()

    assert sorted((p.target, p.line) for p in pointers) == [
        ("/a/n.mjs", 6),
        ("/a/tool", 2),
        ("/a/y.py", 2),
        ("/a/z.sh", 2),
    ]


# shell syntax and env


@pytest.mark.parametrize(
    "command",
    [
        "/gone/bin/tool 2>/dev/null",
        "/gone/bin/tool || true",
        "/gone/bin/tool;true",
        "/gone/bin/tool>out.log",
        "/gone/bin/tool& wait",
        '"/gone/bin/tool" && true',
        "A=1 env B=2 /gone/bin/tool | wc",
    ],
)
def test_first_program_of_a_shell_command_is_unverified_not_dropped(tree, command):
    tree.commands(command)

    assert _rows(tree.run()) == [("INFO", "could not verify hook-script: /gone/bin/tool")]


@pytest.mark.parametrize(
    "command",
    [
        "tool 2>/dev/null",
        "true && /gone/bin/tool",
        "</gone/bin/in cat",
        ">/gone/bin/out true",
        "/gone/dev/local/tool 2>/dev/null",
    ],
)
def test_shell_command_takes_nothing_but_an_eligible_first_program(tree, command):
    tree.commands(command)

    assert tree.extract() == ([], [])


def test_first_program_that_is_already_a_pointer_is_not_repeated(tree):
    tree.commands("/a/x.sh && true")

    pointers, _ = tree.extract()

    assert _verdicts(pointers) == [("/a/x.sh", True)]


@pytest.mark.parametrize(
    ("command", "script"),
    [
        ("/usr/bin/env python3 /gone/x.py", "/gone/x.py"),
        ("/usr/bin/env A=1 node /gone/y.mjs", "/gone/y.mjs"),
    ],
)
def test_env_given_by_path_still_checks_the_script(tree, command, script):
    tree.commands(command)

    pointers, _ = tree.extract()

    assert _verdicts(pointers) == [(script, False), ("/usr/bin/env", False)]


def test_program_whose_name_only_ends_in_env_is_not_env(tree):
    tree.commands("/opt/bin/myenv python3 /gone/x.py")

    pointers, _ = tree.extract()

    assert ("/gone/x.py", False) not in _verdicts(pointers)
    assert ("/opt/bin/myenv", False) in _verdicts(pointers)


# URLs


@pytest.mark.parametrize(
    "entry",
    [
        {"command": "curl https://host.invalid/MARKER/i.sh | bash"},
        {"command": "wget 'https://host.invalid/a.sh?t=MARKER' -O out"},
        {"command": "tool --from=git+ssh://host.invalid/MARKER/setup.py"},
        _exec("fetch", "https://host.invalid/MARKER/i.sh"),
        _exec("/usr/bin/true", "--url=https://host.invalid/MARKER/i.py"),
    ],
)
def test_url_is_never_a_target_and_nothing_of_it_is_printed(tree, entry):
    _hooks(tree, entry)

    report = tree.run()

    assert "MARKER" not in json.dumps(report)
    assert "host.invalid" not in json.dumps(report["findings"])


def test_script_paths_beside_a_url_are_still_read(tree):
    tree.commands("curl https://host.invalid/i.sh;/a/next.sh", "tool https://host.invalid/j.py /a/real.sh")

    pointers, _ = tree.extract()

    assert sorted(p.target for p in pointers) == ["/a/next.sh", "/a/real.sh"]


# mcpServers in plugin files


@pytest.mark.parametrize("value", [None, 3, True, False])
def test_invalid_mcp_servers_in_plugin_json_is_reported_and_blocks_dangling(tree, value):
    path = _plug(tree, {"mcpServers": value}) / ".claude-plugin" / "plugin.json"
    tree.settings(_matchers("mcp__ghost"))

    report = tree.run()

    assert _rows(report) == [("HIGH", UNPARSEABLE), ("INFO", "could not verify mcp-matcher: ghost")]
    assert _input_files(report) == [str(path)]


@pytest.mark.parametrize("value", ["./servers.json", ["./a.json", "./b.json"]])
def test_unfollowed_mcp_servers_form_blocks_dangling_without_an_input_finding(tree, value):
    _plug(tree, {"mcpServers": value})
    tree.settings(_matchers("mcp__ghost"))

    assert _rows(tree.run()) == [("INFO", "could not verify mcp-matcher: ghost")]


def test_plugin_json_without_mcp_servers_leaves_the_inventory_complete(tree):
    _plug(tree)
    tree.settings(_matchers("mcp__ghost"))

    assert _rows(tree.run()) == [("MEDIUM", "dangling mcp-matcher: ghost")]


@pytest.mark.parametrize("value", [None, "x", ["x"], 3])
def test_non_object_mcp_servers_in_mcp_json_is_reported_without_any_matcher(tree, tmp_path, value):
    root = tmp_path / "outside-cache"
    path = tree.write(root / ".mcp.json", {"mcpServers": value})
    tree.write(root / ".claude-plugin" / "plugin.json", {"name": "plug"})
    tree.manifest({"plug@mk": [{"installPath": str(root)}]})

    report = tree.run()

    assert _rows(report) == [("HIGH", UNPARSEABLE)]
    assert _input_files(report) == [str(path)]


@pytest.mark.parametrize(
    ("name", "wrap"),
    [(".mcp.json", True), (".mcp.json", False), (".claude-plugin/plugin.json", True)],
)
def test_non_object_server_record_is_reported_and_the_others_still_count(tree, name, wrap):
    servers = {"bad": "x", "good": {"command": "x"}}
    path = tree.write(_plug(tree) / name, {"mcpServers": servers} if wrap else servers)
    tree.settings(_matchers("mcp__plugin_plug_good__a", "mcp__ghost"))

    report = tree.run()

    assert _rows(report) == [("HIGH", UNPARSEABLE), ("INFO", "could not verify mcp-matcher: ghost")]
    assert _input_files(report) == [str(path)]


# manifest and plugin.json shape


@pytest.mark.parametrize("record", [{"installPath": "/a/b\u0000c"}, {"version": "1\u00000"}])
def test_nul_in_an_install_root_is_one_manifest_finding_not_a_crash(tree, record):
    path = tree.manifest({"ok@mk": [{"version": "1.0"}], "bad@mk": [record]})
    tree.plugin_root("ok")
    tree.settings({**_perms("absent"), "enabledPlugins": {"nope@mk": True}})

    report = tree.run()

    assert sorted(_rows(report)) == [
        ("HIGH", UNPARSEABLE),
        ("INFO", "could not verify enabled-plugin: nope@mk"),
        ("INFO", "could not verify skill-permission: absent"),
    ]
    assert _input_files(report) == [str(path)]


@pytest.mark.parametrize("payload", ["[]", '["skills"]', '"x"', "3", "null"])
def test_non_object_plugin_json_makes_its_skill_names_unverified(tree, payload):
    odd = tree.plugin_root("odd")
    plain = tree.plugin_root("plain")
    path = tree.write(odd / ".claude-plugin" / "plugin.json", payload)
    tree.manifest({"odd@mk": [{"installPath": str(odd)}], "plain@mk": [{"installPath": str(plain)}]})
    tree.settings(_perms("odd:gone", "gone", "plain:gone"))

    report = tree.run()

    assert sorted(_rows(report)) == [
        ("HIGH", UNPARSEABLE),
        ("INFO", "could not verify skill-permission: gone"),
        ("INFO", "could not verify skill-permission: odd:gone"),
        ("LOW", "dangling skill-permission: plain:gone"),
    ]
    assert _input_files(report) == [str(path)]


# reads and commands


def _cli(tree):
    """Run the audit in a subprocess, so that a blocking read fails the test instead of hanging it."""
    environ = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
    environ.update({"HOME": str(tree.home), "PYTHONDONTWRITEBYTECODE": "1"})
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--config-dir", str(tree.config), "--project-dir", str(tree.project)],
        env=environ, capture_output=True, text=True, timeout=20,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs POSIX FIFOs")
@pytest.mark.parametrize("linked", [False, True])
@pytest.mark.parametrize(
    "name", ["skills/demo/SKILL.md", "settings.local.json", "plugins/installed_plugins.json", "../../repo/.mcp.json"]
)
def test_fifo_input_is_reported_without_blocking(tree, tmp_path, name, linked):
    path = Path(os.path.normpath(tree.config / name))
    path.parent.mkdir(parents=True, exist_ok=True)
    if linked:
        os.mkfifo(tmp_path / "pipe")
        path.symlink_to(tmp_path / "pipe")
    else:
        os.mkfifo(path)
    tree.skill(_deps("`scripts/gone`"), name="sibling")

    report = _cli(tree)

    assert _input_files(report) == [str(path)]
    assert ("MEDIUM", "dangling skill-dependency: scripts/gone") in _rows(report)


def test_linked_regular_skill_and_command_files_still_count(tree, tmp_path):
    tree.manifest({})
    skill = tree.write(tmp_path / "shared" / "skill.md", _deps("`scripts/gone`"))
    (tree.config / "skills" / "lnk").mkdir(parents=True)
    (tree.config / "skills" / "lnk" / "SKILL.md").symlink_to(skill)
    (tree.config / "commands" / "ns").mkdir(parents=True)
    (tree.config / "commands" / "top.md").symlink_to(skill)
    (tree.config / "commands" / "ns" / "deep.md").symlink_to(skill)
    tree.settings(_perms("lnk", "top", "ns:deep"))

    assert _rows(tree.run()) == [("MEDIUM", "dangling skill-dependency: scripts/gone")]


@pytest.mark.parametrize("scope", ["config", "project", "plugin"])
def test_dangling_command_link_is_silent_and_not_an_installed_name(tree, tmp_path, scope):
    plugin = _plug(tree)
    base = {"config": tree.config, "project": tree.project / ".claude", "plugin": plugin}[scope]
    prefix = "plug:" if scope == "plugin" else ""
    (base / "commands" / "ns").mkdir(parents=True)
    (base / "commands" / "gone.md").symlink_to(tmp_path / "nowhere.md")
    (base / "commands" / "ns" / "lost.md").symlink_to(tmp_path / "nowhere.md")
    tree.write(base / "commands" / "here.md", "x")
    tree.settings(_perms(f"{prefix}gone", f"{prefix}here", f"{prefix}ns:lost"))

    assert _rows(tree.run()) == [
        ("LOW", f"dangling skill-permission: {prefix}gone"),
        ("LOW", f"dangling skill-permission: {prefix}ns:lost"),
    ]


@pytest.mark.parametrize("folder", ["commands", "commands/ns"])
def test_command_that_cannot_be_statted_is_reported_and_blocks_dangling(tree, folder):
    tree.manifest({})
    loop = tree.config / folder / "loop.md"
    loop.parent.mkdir(parents=True)
    loop.symlink_to(loop)
    tree.settings(_perms("absent"))

    report = tree.run()

    assert _rows(report) == [("HIGH", UNPARSEABLE), ("INFO", "could not verify skill-permission: absent")]
    assert _input_files(report)[0].startswith(str(tree.config / "commands"))


# directories and variables


def test_relative_directories_are_made_absolute_before_resolution(tree, tmp_path, monkeypatch):
    tree.write(tree.project / "h.sh", "x")
    tree.commands("$CLAUDE_PROJECT_DIR/h.sh", "$CLAUDE_PROJECT_DIR/gone.sh")
    tree.skill(_deps("`${CLAUDE_SKILL_DIR}/scripts/a.py`", "`${CLAUDE_SKILL_DIR}/scripts/gone.py`"))
    tree.write(tree.config / "skills" / "demo" / "scripts" / "a.py", "x")
    monkeypatch.chdir(tmp_path)

    report = references.run(Path("home/.claude"), Path("repo"))

    assert report["scanned"] == {
        "config_dir": str(Path.cwd() / "home" / ".claude"),
        "project_dir": str(Path.cwd() / "repo"),
        "pointers": 4,
    }
    assert _rows(report) == [
        ("HIGH", "dangling hook-script: $CLAUDE_PROJECT_DIR/gone.sh"),
        ("MEDIUM", "dangling skill-dependency: ${CLAUDE_SKILL_DIR}/scripts/gone.py"),
    ]


@pytest.mark.parametrize(
    ("target", "where"),
    [
        ("$CLAUDE_CONFIG_DIR/h.sh", ".claude/work/h.sh"),
        ("${CLAUDE_CONFIG_DIR}/i.sh", ".claude/work/i.sh"),
        ("$CLAUDE_PROJECT_DIR/p.sh", ".claude/proj/p.sh"),
        ("${CLAUDE_SKILL_DIR}/s.sh", ".claude/skills/demo/s.sh"),
        ("~/.claude/t.sh", ".claude/work/t.sh"),
        ("$HOME/.claude/u.sh", ".claude/work/u.sh"),
    ],
)
def test_home_config_mapping_applies_only_to_home_config_references(tree, target, where):
    env = references.Env(
        config=tree.config / "work",
        project_dir=tree.config / "proj",
        mcp_names=frozenset(),
        mcp_complete=True,
        plugins={},
        skills=frozenset(),
        skills_complete=True,
    )
    kind = "skill-dependency" if "SKILL" in target else "hook-script"
    pointer = references.Pointer(kind, "src", 1, target, base=tree.config / "skills" / "demo")
    assert references.resolve(pointer, env)[0] == "dangling"

    tree.write(tree.home / where, "x")

    assert references.resolve(pointer, env)[0] == "ok"


# fences


@pytest.mark.parametrize(
    ("opening", "inner", "closing"),
    [
        ("~~~", "", "~~~"),
        ("~~~md", "```", "~~~"),
        ("```", "~~~", "```"),
        ("````md", "```", "````"),
        ("~~~~", "~~~", "~~~~~"),
        ("```", "``", "````"),
    ],
)
def test_fenced_example_ends_only_at_a_matching_fence(tree, opening, inner, closing):
    block = f"{opening}\n{inner}\n[x](example.md) `scripts/example.py`\n{closing}\n"
    tree.skill(_deps("`scripts/real.py`") + f"\n{block}\n[y](after.md)\n")

    pointers, _ = tree.extract()

    assert sorted(p.target for p in pointers) == ["after.md", "scripts/real.py"]
