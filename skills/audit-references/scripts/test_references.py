"""Tests for pointer extraction, the bounded enumerator and the exclusion filter."""

import dataclasses
import os

import pytest

import references

UNPARSEABLE = "audit input unparseable; results incomplete"
UNRECOGNIZED = "compound command or unrecognized launcher"
SETTINGS = [
    ("config", "settings.json"),
    ("config", "settings.local.json"),
    ("project", "settings.json"),
    ("project", "settings.local.json"),
]


def _verdicts(pointers):
    """(target, is_unverified) for every hook-script pointer, sorted."""
    assert {p.kind for p in pointers} <= {"hook-script"}
    return sorted((p.target, p.unverified is not None) for p in pointers)


def test_kinds_and_header_are_the_published_strings():
    assert references.KINDS == ("hook-script", "mcp-matcher", "skill-permission", "enabled-plugin", "skill-dependency")
    assert references.HEADER == (
        "Config surface only. dev/local citations and project-memory claims are not checked here: see home PRD 00081."
    )


def test_pointer_is_immutable_with_quiet_defaults():
    pointer = references.Pointer("hook-script", "s.json", None, "/a.py")

    assert (pointer.unverified, pointer.base, pointer.prefix) == (None, None, False)
    with pytest.raises(dataclasses.FrozenInstanceError):
        pointer.target = "/b.py"


def test_missing_mjs_hook_is_enumerated_with_source_and_line(tree):
    path = tree.settings(
        "{\n"
        '  "hooks": {\n'
        '    "Stop": [{"hooks": [\n'
        '      {"type": "command", "command": "node /gone/stop.mjs"},\n'
        '      {"type": "command",\n'
        '       "command": "/gone/other.sh"}\n'
        "    ]}]\n"
        "  }\n"
        "}\n"
    )

    pointers, problems = tree.extract()

    expected = [
        references.Pointer("hook-script", str(path), 4, "/gone/stop.mjs"),
        references.Pointer("hook-script", str(path), 6, "/gone/other.sh"),
    ]
    assert sorted(pointers, key=lambda p: p.line) == expected
    assert problems == []


def test_line_is_searched_after_the_owning_key_and_repeats_advance(tree):
    tree.settings(
        "{\n"
        '  "env": {"X": "/a/x.sh"},\n'
        '  "hooks": {"Stop": [{"hooks": [\n'
        '    {"command": "/a/x.sh"},\n'
        '    {"command": "/a/x.sh"}\n'
        "  ]}]}\n"
        "}\n"
    )

    pointers, _ = tree.extract()

    assert sorted(p.line for p in pointers) == [4, 5]


def test_line_is_none_when_the_quoted_string_is_not_in_the_text(tree):
    tree.settings('{"hooks": {"Stop": [{"hooks": [{"command": "\\/a\\/x.sh"}]}]}}')

    pointers, _ = tree.extract()

    assert [(p.target, p.line) for p in pointers] == [("/a/x.sh", None)]


@pytest.mark.parametrize(
    ("command", "targets"),
    [
        ("/a/run", ["/a/run"]),
        ("python3 /a/x.py", ["/a/x.py"]),
        ("python /a/y", ["/a/y"]),
        ("node ./lib/z.cjs --flag", ["./lib/z.cjs"]),
        ("bun /a/t.ts", ["/a/t.ts"]),
        ("sh /a/s.sh", ["/a/s.sh"]),
        ("zsh /a/z", ["/a/z"]),
        ('bash "/a b/c.sh"', ["/a b/c.sh"]),
        ("/usr/bin/python3 /a/x.py", ["/a/x.py", "/usr/bin/python3"]),
        ("A=1 B=/no/p.q /a/run", ["/a/run"]),
        ("env A=1 B=2 python3 /a/x.py", ["/a/x.py"]),
        ("A=1 env B=2 /a/run", ["/a/run"]),
        ("python3 $HOME/h/a.py", ["$HOME/h/a.py"]),
        ('python3 "$ROOT/a.py"', ["$ROOT/a.py"]),
        ("~/h/a.sh", ["~/h/a.sh"]),
    ],
)
def test_plain_command_gives_checkable_script_pointers(tree, command, targets):
    tree.commands(command)

    pointers, _ = tree.extract()

    assert _verdicts(pointers) == [(target, False) for target in sorted(targets)]


@pytest.mark.parametrize("command", ["ruff check", "git status", "python3", "A=/a/b true", ""])
def test_bare_program_name_is_not_a_pointer(tree, command):
    tree.commands(command)

    assert tree.extract() == ([], [])


@pytest.mark.parametrize(
    ("command", "targets"),
    [
        ("cd /tmp && python3 /a/x.py", ["/a/x.py"]),
        ("/a/one.sh ; /a/two.bash", ["/a/one.sh", "/a/two.bash"]),
        ("/a/bin/tool | /a/f.js", ["/a/bin/tool", "/a/f.js"]),
        ("cat < /a/in.sh > /a/out.py", ["/a/in.sh", "/a/out.py"]),
        ("( /a/sub.cjs )", ["/a/sub.cjs"]),
        ("echo `date` /a/t.ts", ["/a/t.ts"]),
        ("echo hi\n/a/next.sh", ["/a/next.sh"]),
        ("/a/run.sh \\\n --go", ["/a/run.sh"]),
        ('python3 /a/q.py "a|b"', ["/a/q.py"]),
        ("python3 '$ROOT/a.py'", ["$ROOT/a.py"]),
        ("python3.11 /a/v.py", ["/a/v.py"]),
        ("mypython /a/m.py", ["/a/m.py"]),
        ("python3 local.py", ["local.py"]),
        ("tool --cfg=k=/a/c.mjs", ["/a/c.mjs"]),
        ("tool /a/notes.shx /a/data.json /a/real.sh", ["/a/real.sh"]),
        ("python3 /a/x.py; true", ["/a/x.py"]),
        ("(/a/sub.cjs)", ["/a/sub.cjs"]),
        ("/a/x.sh&&/a/y.sh||`/a/z.sh`", ["/a/x.sh", "/a/y.sh", "/a/z.sh"]),
        ("true </a/in.sh>/a/out.py", ["/a/in.sh", "/a/out.py"]),
    ],
)
def test_unrecognized_shape_gives_only_unverified_pointers(tree, command, targets):
    tree.commands(command)

    pointers, _ = tree.extract()

    assert _verdicts(pointers) == [(target, True) for target in sorted(targets)]


def test_compound_command_names_why_it_is_unverified(tree):
    tree.commands("true && /a/x.sh")

    pointers, _ = tree.extract()

    assert [p.unverified for p in pointers] == [UNRECOGNIZED]


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("node -c /a/check.js", [("/a/check.js", True), ("node", True)]),
        ("python3 -m pytest", [("python3", True)]),
        # The quoted segment is split into parts: a target is never the segment itself.
        ("bash -c 'node /a/in.mjs'", [("/a/in.mjs", True), ("bash", True)]),
        # Word 0 is a path, so it stays a pointer; the flagged guess is its basename.
        ("/opt/bin/bash -e /a/e.sh", [("/a/e.sh", True), ("/opt/bin/bash", False), ("bash", True)]),
    ],
)
def test_interpreter_flag_stops_the_script_guess(tree, command, expected):
    tree.commands(command)

    pointers, _ = tree.extract()

    assert _verdicts(pointers) == expected


def test_unbalanced_quote_never_yields_a_checkable_pointer(tree):
    tree.commands('/a/x.sh "unterminated', "/a/good.sh")

    pointers, _ = tree.extract()

    assert [p.target for p in pointers if p.unverified is None] == ["/a/good.sh"]


def test_target_never_carries_the_command_or_its_secrets(tree):
    tree.commands('curl -H "Authorization: Bearer S3CRET" https://h/i | bash /a/s.sh')

    pointers, _ = tree.extract()

    assert [p.target for p in pointers] == ["/a/s.sh"]
    assert "S3CRET" not in repr(pointers)


@pytest.mark.parametrize(
    ("matcher", "expected"),
    [
        ("mcp__alpha", [("alpha", True, False)]),
        ("mcp__beta-2__.*", [("beta-2", False, False)]),
        ("mcp__my_srv__do_thing-1", [("my_srv", False, False)]),
        ("Bash|mcp__a__x|mcp__b|Edit", [("a", False, False), ("b", True, False)]),
        ("mcp__.*", []),
        ("Bash|Edit", []),
        ("mcp_alpha|mcpx__alpha", []),
        ("", []),
        ("mcp__gamma.*", [("mcp__gamma.*", False, True)]),
        ("^mcp__d__x$", [("^mcp__d__x$", False, True)]),
        ("x_mcp__e|mcp__f", [("f", True, False), ("x_mcp__e", False, True)]),
    ],
)
def test_matcher_parts_become_namespace_pointers(tree, matcher, expected):
    path = tree.settings({"hooks": {"PreToolUse": [{"matcher": matcher, "hooks": []}]}})

    pointers, _ = tree.extract()

    assert sorted((p.target, p.prefix, p.unverified is not None) for p in pointers) == expected
    assert all((p.kind, p.source) == ("mcp-matcher", str(path)) and p.line for p in pointers)


def test_skill_permissions_are_read_from_allow_deny_and_ask(tree):
    path = tree.settings(
        "{\n"
        '  "permissions": {\n'
        '    "allow": ["Skill(not-installed)", "Skill(*)", "Bash(echo Skill(no))"],\n'
        '    "deny": ["Skill(plug:tool)", "SkillX(nope)"],\n'
        '    "ask": ["Skill(asked)", "Read"]\n'
        "  }\n"
        "}\n"
    )

    pointers, problems = tree.extract()

    assert sorted(pointers, key=lambda p: p.line) == [
        references.Pointer("skill-permission", str(path), 3, "not-installed"),
        references.Pointer("skill-permission", str(path), 4, "plug:tool"),
        references.Pointer("skill-permission", str(path), 5, "asked"),
    ]
    assert problems == []


def test_only_plugins_enabled_with_true_are_pointers(tree):
    path = tree.settings(
        "{\n"
        '  "enabledPlugins": {\n'
        '    "one@market": true,\n'
        '    "off@market": false,\n'
        '    "num@market": 1,\n'
        '    "two@other": true\n'
        "  }\n"
        "}\n"
    )

    pointers, _ = tree.extract()

    assert sorted(pointers, key=lambda p: p.line) == [
        references.Pointer("enabled-plugin", str(path), 3, "one@market"),
        references.Pointer("enabled-plugin", str(path), 6, "two@other"),
    ]


@pytest.mark.parametrize(("scope", "name"), SETTINGS)
def test_each_of_the_four_settings_files_is_read_from_the_passed_dirs(tree, tmp_path, monkeypatch, scope, name):
    base = tree.config if scope == "config" else tree.project / ".claude"
    path = tree.write(base / name, {"permissions": {"allow": [f"Skill({scope}-{name})"]}})
    decoy = tree.write(tmp_path / "cwd" / ".claude" / "settings.json", {"permissions": {"allow": ["Skill(cwd)"]}})
    monkeypatch.chdir(decoy.parent.parent)

    pointers, _ = tree.extract()

    assert [(p.source, p.target) for p in pointers] == [(str(path), f"{scope}-{name}")]


def test_absent_files_and_absent_blocks_are_silent(tree):
    assert tree.extract() == ([], [])

    tree.settings({"env": {"A": "1"}})

    assert tree.extract() == ([], [])


@pytest.mark.parametrize("payload", [b'{"a": 1', b"[]", b"null", b"\xff\xfe{}"])
def test_broken_settings_file_is_reported_and_others_still_read(tree, payload):
    broken = tree.settings(payload)
    tree.write(tree.project / ".claude" / "settings.json", {"permissions": {"allow": ["Skill(ok)"]}})

    pointers, problems = tree.extract()

    assert [p.target for p in pointers] == ["ok"]
    [finding] = problems
    assert (finding.severity, finding.title, finding.file) == ("HIGH", UNPARSEABLE, str(broken))
    assert finding.audit == "references"
    assert finding.fix


@pytest.mark.parametrize(
    ("block", "good", "target"),
    [
        ({"hooks": ["/a/x.sh"]}, {"enabledPlugins": {"k@m": True}}, "k@m"),
        ({"hooks": "/a/x.sh"}, {"permissions": {"deny": ["Skill(kept)"]}}, "kept"),
        ({"permissions": ["Skill(a)"]}, {"enabledPlugins": {"k@m": True}}, "k@m"),
        ({"permissions": {"allow": "Skill(a)"}}, {"enabledPlugins": {"k@m": True}}, "k@m"),
        ({"enabledPlugins": ["a@b"]}, {"permissions": {"deny": ["Skill(kept)"]}}, "kept"),
    ],
)
def test_wrongly_typed_node_is_reported_and_skipped(tree, block, good, target):
    path = tree.settings({**block, **good})

    pointers, problems = tree.extract()

    assert [p.target for p in pointers] == [target]
    assert [(f.title, f.file, f.audit) for f in problems] == [(UNPARSEABLE, str(path), "references")]


def test_input_findings_are_appended_once_per_path(tree):
    first = tree.settings({"hooks": [], "enabledPlugins": [], "permissions": 3})
    second = tree.write(tree.config / "settings.local.json", {"hooks": 1})

    _, problems = tree.extract()

    assert sorted(f.file for f in problems) == sorted([str(first), str(second)])


def _deps(*lines):
    return "## Dependencies\n" + "".join(f"- {line}\n" for line in lines)


def test_backticked_paths_and_links_are_dependencies_with_base_and_line(tree):
    path = tree.skill(
        "---\n"
        "name: demo\n"
        "---\n"
        "See `scripts/outside-before.py`.\n"
        "\n"
        "## Dependencies\n"
        "\n"
        "- `scripts/broken.py` and `references/a.md`\n"
        "- [guide](other.md) and [sec](dir/z.md#part)\n"
        "\n"
        "## Usage\n"
        "`scripts/outside-after.py` [no](no.md)\n"
    )

    pointers, problems = tree.extract()

    expected = [("dir/z.md", 9), ("other.md", 9), ("references/a.md", 8), ("scripts/broken.py", 8)]
    assert sorted((p.target, p.line) for p in pointers) == expected
    assert {(p.kind, p.source, p.base, p.unverified) for p in pointers} == {
        ("skill-dependency", str(path), path.parent, None)
    }
    assert problems == []


@pytest.mark.parametrize(
    "span",
    ["~/a", "/opt/tool", "$HOME/a", "./a", "../a", "scripts/a", "references/a", "reference/a", "assets/a"],
)
def test_backticked_word_with_a_path_prefix_is_a_dependency(tree, span):
    tree.skill(_deps(f"`{span}`"))

    pointers, _ = tree.extract()

    assert [p.target for p in pointers] == [span]


@pytest.mark.parametrize(
    "line",
    [
        "`/review`",
        "`script/a.py`",
        "`myscripts/a.py`",
        "`docs/a.md`",
        "`python3 scripts/a.py`",
        "`git`",
        "scripts/unticked.py",
        "[web](https://example.com/a.md)",
        "[web](http://example.com/a)",
        "[top](#anchor)",
    ],
)
def test_other_prose_is_not_a_dependency(tree, line):
    tree.skill(_deps(line))

    assert tree.extract() == ([], [])


def test_fenced_example_inside_the_section_is_not_a_dependency(tree):
    tree.skill(_deps("`scripts/real.py`") + "\n```md\n[x](path/to/file.md) `scripts/example.py`\n```\n[y](after.md)\n")

    pointers, _ = tree.extract()

    assert sorted(p.target for p in pointers) == ["after.md", "scripts/real.py"]


def test_skill_without_a_dependencies_section_gives_nothing(tree):
    tree.skill("## Usage\n`scripts/a.py`\n")
    tree.skill("", name="empty")

    assert tree.extract() == ([], [])


def test_local_synced_project_and_symlinked_skills_are_read(tree, tmp_path):
    config_skills = tree.config / "skills"
    local = tree.skill(_deps("`scripts/local`"), name="one")
    synced = tree.skill(_deps("`scripts/synced`"), name="two", root=config_skills / "synced" / "acct")
    project = tree.skill(_deps("`scripts/project`"), name="three", root=tree.project / ".claude" / "skills")
    tree.skill(_deps("`scripts/linked`"), name="real", root=tmp_path / "elsewhere")
    (config_skills / "link").symlink_to(tmp_path / "elsewhere" / "real", target_is_directory=True)

    pointers, _ = tree.extract()

    linked = config_skills / "link" / "SKILL.md"
    assert sorted((p.target, p.source, p.base) for p in pointers) == sorted(
        (f"scripts/{name}", str(path), path.parent)
        for name, path in [("local", local), ("synced", synced), ("project", project), ("linked", linked)]
    )


def test_skills_outside_the_fixed_depths_are_not_read(tree):
    tree.skill(_deps("`scripts/deep`"), name="b", root=tree.config / "skills" / "a")
    tree.skill(_deps("`scripts/ps`"), name="s", root=tree.project / ".claude" / "skills" / "synced" / "acct")

    assert tree.extract() == ([], [])


def test_entry_budget_hit_adds_one_input_finding(tree, monkeypatch):
    for name in ("a", "b", "c"):
        tree.skill(_deps(f"`scripts/{name}`"), name=name)
    pointers, problems = tree.extract()
    assert (len(pointers), problems) == (3, [])

    monkeypatch.setattr(references, "MAX_ENTRIES", 1)
    pointers, problems = tree.extract()

    assert len(pointers) < 3
    assert [(f.severity, f.title, f.audit) for f in problems] == [("HIGH", UNPARSEABLE, "references")]


def test_limits_have_the_planned_values():
    assert (references.MAX_ENTRIES, references.MAX_FILE_BYTES) == (20000, 5 * 1024 * 1024)


def test_oversized_skill_file_is_reported_and_its_sibling_still_read(tree, monkeypatch):
    small = _deps("`scripts/small`")
    big = tree.skill(_deps("`scripts/big`") + "x" * 200, name="big")
    tree.skill(small, name="small")
    monkeypatch.setattr(references, "MAX_FILE_BYTES", len(small))

    pointers, problems = tree.extract()

    assert [p.target for p in pointers] == ["scripts/small"]
    assert [(f.title, f.file) for f in problems] == [(UNPARSEABLE, str(big))]


def test_oversized_settings_file_is_reported(tree, monkeypatch):
    path = tree.settings({"permissions": {"allow": ["Skill(x)"]}})
    monkeypatch.setattr(references, "MAX_FILE_BYTES", 10)

    pointers, problems = tree.extract()

    assert pointers == []
    assert [(f.title, f.file) for f in problems] == [(UNPARSEABLE, str(path))]


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="needs an unprivileged POSIX user")
def test_unreadable_skill_file_is_reported(tree):
    path = tree.skill(_deps("`scripts/a`"))
    path.chmod(0)

    pointers, problems = tree.extract()

    assert pointers == []
    assert [(f.title, f.file) for f in problems] == [(UNPARSEABLE, str(path))]


@pytest.mark.parametrize("scope", ["config", "project"])
def test_third_level_command_folder_adds_one_input_finding(tree, scope):
    root = tree.config if scope == "config" else tree.project / ".claude"
    tree.write(root / "commands" / "top.md", "x")
    tree.write(root / "commands" / "ns" / "ok.md", "x")
    assert tree.extract() == ([], [])

    tree.write(root / "commands" / "ns" / "deeper" / "hidden.md", "x")
    _, problems = tree.extract()

    [finding] = problems
    assert (finding.title, finding.audit) == (UNPARSEABLE, "references")
    assert finding.file.startswith(str(root / "commands"))


@pytest.mark.parametrize(
    "command",
    [
        "/a/dev/local/x.sh",
        "tool --script=dev/local/x.mjs",
        "tool dev/./local/x.mjs",
        "tool /a/dev/tmp/../local/x.py",
        "~/dev/local/x.sh",
        "python3 $HOME/dev/local/x.py",
        "/h/.claude/projects/x/memory/a.sh",
        "tool projects/x/memory/a.py",
        "tool '--note dev/local/x /a/y.sh'",
        "true && /a/dev/local/x.sh",
        "(dev/local/x.sh)",
        "true;projects/x/memory/a.sh",
    ],
)
def test_excluded_hook_path_is_never_enumerated(tree, command):
    tree.commands(command)

    assert tree.extract() == ([], [])


def test_excluded_path_inside_bash_c_leaves_only_the_interpreter(tree):
    tree.commands("bash -c 'node dev/./local/x.mjs'")

    pointers, _ = tree.extract()

    assert [(p.target, p.unverified is not None) for p in pointers] == [("bash", True)]


@pytest.mark.parametrize(
    "target",
    [
        "/opt/memory/x.py",
        "/opt/dev/local-tools/x.mjs",
        "/opt/mydev/local/x.sh",
        "/opt/local/dev/x.sh",
        "/opt/dev/x/local/y.sh",
        "/h/projects/memory/a.sh",
        "/h/projects/a/b/memory/a.sh",
        "/h/OLD-MEMORY.md/run",
        "memory/x.py",
    ],
)
def test_lookalike_hook_path_is_still_enumerated(tree, target):
    tree.commands(target, "/a/dev/local/dropped.sh")

    pointers, _ = tree.extract()

    assert [p.target for p in pointers] == [target]


def test_home_directory_is_expanded_before_exclusion(tree, tmp_path, monkeypatch):
    tree.commands("~/x.sh", "/a/kept.sh")
    monkeypatch.setenv("HOME", str(tmp_path / "dev" / "local"))

    pointers, _ = tree.extract()

    assert [p.target for p in pointers] == ["/a/kept.sh"]


def test_excluded_dependencies_are_never_enumerated(tree):
    tree.skill(
        _deps(
            "`./dev/local/a.md`",
            "`~/.claude/projects/x/memory/a.md`",
            "`/h/notes/MEMORY.md`",
            "[m](MEMORY.md)",
            "[n](memory/notes.md)",
            "[d](dev/local/b.md#top)",
            "[k](/opt/memory/kept.md)",
            "[l](docs/memory/kept.md)",
            "[o](MEMORY.md.bak)",
        )
    )

    pointers, _ = tree.extract()

    assert sorted(p.target for p in pointers) == ["/opt/memory/kept.md", "MEMORY.md.bak", "docs/memory/kept.md"]
