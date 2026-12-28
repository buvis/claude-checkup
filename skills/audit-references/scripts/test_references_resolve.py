"""Tests for pointer resolution, the findings report and the CLI."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import references

UNPARSEABLE = "audit input unparseable; results incomplete"
UNRECOGNIZED = "compound command or unrecognized launcher"
SCRIPT = Path(__file__).parent / "references.py"
UNPRIVILEGED = pytest.mark.skipif(
    not hasattr(os, "geteuid") or os.geteuid() == 0, reason="needs an unprivileged POSIX user"
)


def _env(tree, **fields):
    values = {
        "config": tree.config,
        "project_dir": tree.project,
        "mcp_names": frozenset(),
        "mcp_complete": True,
        "plugins": {},
        "skills": frozenset(),
        "skills_complete": True,
    }
    values.update(fields)
    return references.Env(**values)


def _status(env, kind, target, **fields):
    status, reason = references.resolve(references.Pointer(kind, "src", 1, target, **fields), env)
    assert status == "ok" or reason
    return status


def _rows(report):
    return [(f["severity"], f["title"]) for f in report["findings"]]


def _titles(report):
    return sorted(f["title"] for f in report["findings"])


def _perms(*names):
    return {"permissions": {"allow": [f"Skill({name})" for name in names]}}


def _matchers(*matchers):
    return {"hooks": {"PreToolUse": [{"matcher": m, "hooks": []} for m in matchers]}}


def _deps(*lines):
    return "## Dependencies\n" + "".join(f"- {line}\n" for line in lines)


# resolve: paths


@pytest.mark.parametrize(
    ("target", "where"),
    [
        ("~/h/a.sh", "home/h/a.sh"),
        ("$HOME/h/b.sh", "home/h/b.sh"),
        ("${HOME}/h/c.sh", "home/h/c.sh"),
        ("$CLAUDE_CONFIG_DIR/d.sh", "cfg/d.sh"),
        ("$CLAUDE_PROJECT_DIR/e.sh", "repo/e.sh"),
        ("~/.claude/f.sh", "cfg/f.sh"),
    ],
)
def test_path_variables_expand_to_the_env_locations(tree, tmp_path, target, where):
    env = _env(tree, config=tmp_path / "cfg")
    assert _status(env, "hook-script", target) == "dangling"

    tree.write(tmp_path / where, "x")

    assert _status(env, "hook-script", target) == "ok"


def test_skill_dir_variable_and_relative_dependency_resolve_against_base(tree, tmp_path, monkeypatch):
    base = tmp_path / "skill"
    tree.write(tmp_path / "cwd" / "scripts" / "a.py", "x")
    monkeypatch.chdir(tmp_path / "cwd")
    env = _env(tree)
    for target in ("${CLAUDE_SKILL_DIR}/scripts/a.py", "scripts/a.py"):
        assert _status(env, "skill-dependency", target, base=base) == "dangling"

    tree.write(base / "scripts" / "a.py", "x")

    for target in ("${CLAUDE_SKILL_DIR}/scripts/a.py", "scripts/a.py"):
        assert _status(env, "skill-dependency", target, base=base) == "ok"


@pytest.mark.parametrize(
    "target",
    ["/a/$ROOT/x", "/a/*.sh", "/a/x?.sh", "/a/[ab].sh", "/a/<name>.sh", "/a/{x}.sh", "~nobody/x.sh",
     "local.sh", "./rel/x.sh", "/" + "a" * 5000],
)
def test_path_that_cannot_be_checked_is_unverified(tree, target):
    assert _status(_env(tree), "hook-script", target) == "unverified"


def test_broken_symlink_is_dangling(tree, tmp_path):
    (tmp_path / "link.sh").symlink_to(tmp_path / "gone.sh")

    assert _status(_env(tree), "hook-script", str(tmp_path / "link.sh")) == "dangling"


def test_missing_dependency_link_with_percent_is_unverified(tree, tmp_path):
    env = _env(tree)

    assert _status(env, "skill-dependency", "a%20b.md", base=tmp_path) == "unverified"
    assert _status(env, "skill-dependency", "a-20b.md", base=tmp_path) == "dangling"


def test_extraction_reason_wins_except_for_an_existing_dependency(tree, tmp_path):
    present = str(tree.write(tmp_path / "here.sh", "x"))
    env = _env(tree)
    hook = references.Pointer("hook-script", "s", 1, present, unverified="why-a")
    missing = references.Pointer("skill-dependency", "s", 1, "nope", unverified="why-b", base=tmp_path)

    assert references.resolve(hook, env) == ("unverified", "why-a")
    assert references.resolve(missing, env) == ("unverified", "why-b")
    assert _status(env, "skill-dependency", present, base=tmp_path, unverified="why-c") == "ok"


# resolve: a hook below ~/.claude while the audited config dir is elsewhere


def _resolve_hook(tree, target, config, **fields):
    return references.resolve(references.Pointer("hook-script", "src", 1, target), _env(tree, config=config, **fields))


def test_hook_in_the_real_home_is_not_dangling(tree, tmp_path):
    config = tmp_path / "cfg"
    tree.write(tree.home / ".claude" / "hooks" / "a.sh", "x")
    commands = [{"command": f"~/.claude/hooks/{name}.sh"} for name in ("a", "b")]
    tree.write(config / "settings.json", {"hooks": {"Stop": [{"hooks": commands}]}})

    for prefix in ("~", "$HOME", "${HOME}", str(tree.home)):
        assert _resolve_hook(tree, f"{prefix}/.claude/hooks/a.sh", config) == ("ok", "")
    assert _rows(references.run(config, tree.project)) == [("HIGH", "dangling hook-script: ~/.claude/hooks/b.sh")]


def test_hook_missing_from_the_real_home_is_looked_up_in_the_config_dir(tree, tmp_path):
    config = tmp_path / "cfg"
    tree.write(config / "hooks" / "a.sh", "x")
    tree.write(config / "tool" / "b.sh", "x")
    # a file where the target needs a folder: "not a directory" also counts as missing
    tree.write(tree.home / ".claude" / "tool", "x")

    assert _resolve_hook(tree, "~/.claude/hooks/a.sh", config) == ("ok", "")
    assert _resolve_hook(tree, "~/.claude/tool/b.sh", config) == ("ok", "")
    # missing in both, also when the same name exists at another position
    assert _resolve_hook(tree, "~/.claude/a.sh", config)[0] == "dangling"
    assert _resolve_hook(tree, "~/.claude/hooks/a.sh", tmp_path / "other")[0] == "dangling"


@pytest.mark.parametrize(
    ("target", "present"),
    [
        ("$CLAUDE_CONFIG_DIR/a.sh", "home/.claude/a.sh"),
        ("${CLAUDE_PROJECT_DIR}/.claude/a.sh", "cfg/a.sh"),
        ("~/.claude-old/a.sh", "cfg/a.sh"),
        ("~/x/.claude/a.sh", "cfg/a.sh"),
    ],
)
def test_hook_outside_the_home_claude_dir_has_one_location(tree, tmp_path, target, present):
    tree.write(tmp_path / present, "x")

    # the project is the home, so that the project target also expands below ~/.claude
    assert _resolve_hook(tree, target, tmp_path / "cfg", project_dir=tree.home)[0] == "dangling"


def test_hook_lookup_stops_at_the_first_path_that_cannot_be_checked(tree, tmp_path):
    home, config = tree.home / ".claude", tmp_path / "cfg"
    uncheckable = ("unverified", "the path cannot be checked")
    tree.write(config / "home-loop.sh", "x")
    tree.write(home / "config-loop.sh", "x")
    for loop in (home / "home-loop.sh", config / "config-loop.sh", config / "only-config-loop.sh"):
        loop.symlink_to(loop)

    assert _resolve_hook(tree, "~/.claude/home-loop.sh", config) == uncheckable
    assert _resolve_hook(tree, "~/.claude/config-loop.sh", config) == ("ok", "")
    assert _resolve_hook(tree, "~/.claude/only-config-loop.sh", config) == uncheckable
    assert _resolve_hook(tree, "~/.claude/a\0b.sh", config) == uncheckable


def test_skill_dependency_below_home_claude_is_only_looked_up_in_the_config_dir(tree, tmp_path):
    env = _env(tree, config=tmp_path / "cfg")
    tree.write(tree.home / ".claude" / "a.md", "x")
    tree.write(tmp_path / "cfg" / "b.md", "x")

    assert _status(env, "skill-dependency", "~/.claude/a.md", base=tmp_path) == "dangling"
    assert _status(env, "skill-dependency", "~/.claude/b.md", base=tmp_path) == "ok"


# resolve: mcp, skills, plugins


@pytest.mark.parametrize(
    ("target", "prefix", "expected"),
    [
        ("foo", True, "ok"),
        ("foobar", False, "ok"),
        ("foo", False, "dangling"),
        ("oobar", True, "dangling"),
        ("foobarbaz", True, "dangling"),
        ("claude_ai_Docs", False, "unverified"),
        ("claude_ai_Mail", True, "unverified"),
        ("ide", False, "unverified"),
        ("claude-in-chrome", False, "unverified"),
        ("ides", False, "dangling"),
        ("claude_aix", False, "dangling"),
    ],
)
def test_matcher_namespace_against_configured_servers(tree, target, prefix, expected):
    env = _env(tree, mcp_names=frozenset({"zed", "foobar"}))

    assert _status(env, "mcp-matcher", target, prefix=prefix) == expected


def test_absent_server_is_only_unverified_when_the_inventory_is_incomplete(tree):
    env = _env(tree, mcp_names=frozenset({"zed"}), mcp_complete=False)

    assert _status(env, "mcp-matcher", "gone") == "unverified"
    assert _status(env, "mcp-matcher", "zed") == "ok"


def test_builtin_skill_list_is_the_published_one():
    assert set(references.BUILTIN_SKILLS) == set(
        "init review security-review code-review simplify update-config keybindings-help loop schedule "
        "claude-api dataviz fewer-permission-prompts run".split()
    )


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        ("tidy", "ok"),
        ("tidy:*", "ok"),
        ("tidy some args", "ok"),
        ("git:commit", "ok"),
        ("git:commit:*", "ok"),
        ("superpowers:*", "ok"),
        ("superpowers", "dangling"),
        ("superpower:*", "dangling"),
        ("tid", "dangling"),
        ("tidyup", "dangling"),
        ("git:push", "dangling"),
        ("superpowers:gone", "dangling"),
        ("review", "unverified"),
        ("reviewer", "dangling"),
        ("tid*", "unverified"),
    ],
)
def test_skill_permission_against_the_inventory(tree, tmp_path, target, expected):
    env = _env(tree, skills=frozenset({"tidy", "git:commit"}), plugins={"superpowers@mk": (tmp_path,)})

    assert _status(env, "skill-permission", target) == expected


@pytest.mark.parametrize("fields", [{"skills_complete": False}, {"plugins": None}])
def test_missing_skill_is_unverified_when_the_search_space_was_not_read(tree, fields):
    env = _env(tree, skills=frozenset({"tidy"}), **fields)

    assert _status(env, "skill-permission", "gone") == "unverified"
    assert _status(env, "skill-permission", "tidy") == "ok"


@pytest.mark.parametrize("key", ["skills", "commands"])
def test_plugin_with_custom_paths_makes_its_names_and_bare_names_unverified(tree, key):
    custom = tree.plugin_root("custom", {key: ["./elsewhere"]})
    plain = tree.plugin_root("plain")
    env = _env(tree, plugins={"plain@mk": (plain,), "custom@mk": (custom,)})

    assert _status(env, "skill-permission", "custom:gone") == "unverified"
    assert _status(env, "skill-permission", "gone") == "unverified"
    assert _status(env, "skill-permission", "plain:gone") == "dangling"


@pytest.mark.parametrize(
    ("plugins", "target", "expected"),
    [
        ({"a@mk": ()}, "a@mk", "ok"),
        ({"a@mk": ()}, "a@other", "dangling"),
        ({"a@mk": ()}, "a", "dangling"),
        ({}, "b@mk", "dangling"),
        (None, "a@mk", "unverified"),
    ],
)
def test_enabled_plugin_must_be_a_manifest_key(tree, plugins, target, expected):
    assert _status(_env(tree, plugins=plugins), "enabled-plugin", target) == expected


# run: findings


def test_missing_hook_script_is_one_high_finding_at_file_and_line(tree, tmp_path):
    present = tree.write(tmp_path / "ok.sh", "x")
    gone = str(tmp_path / "gone.sh")
    path = tree.settings(
        '{\n  "hooks": {"Stop": [{"hooks": [\n'
        f'    {{"command": "{present}"}},\n'
        f'    {{"command": "{gone}"}}\n'
        "  ]}]}\n}\n"
    )

    report = tree.run()

    [finding] = report["findings"]
    assert (finding["severity"], finding["title"]) == ("HIGH", f"dangling hook-script: {gone}")
    assert (finding["file"], finding["line"], finding["audit"]) == (str(path), 4, "references")
    assert report["audit"] == "references"
    assert report["header"] == references.HEADER
    assert report["scanned"] == {"config_dir": str(tree.config), "project_dir": str(tree.project), "pointers": 2}
    assert report["summary"] == {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 0, "LOW": 0, "INFO": 0}


def test_every_kind_has_its_severity_and_findings_follow_kind_order(tree):
    tree.manifest({})
    skill = tree.skill(_deps("`scripts/gone.py`", "[x](gone.md)"))
    tree.settings(
        {
            "enabledPlugins": {"nope@mk": True},
            **_perms("absent"),
            "hooks": {"PreToolUse": [{"matcher": "mcp__ghost__x", "hooks": [{"command": "/gone/h.sh"}]}]},
        }
    )
    tree.write(tree.config / "settings.local.json", {"hooks": []})

    report = tree.run()

    rows = _rows(report)
    assert rows[:5] == [
        ("HIGH", UNPARSEABLE),
        ("HIGH", "dangling hook-script: /gone/h.sh"),
        ("MEDIUM", "dangling mcp-matcher: ghost"),
        ("LOW", "dangling skill-permission: absent"),
        ("MEDIUM", "dangling enabled-plugin: nope@mk"),
    ]
    assert sorted(rows[5:]) == [
        ("MEDIUM", "dangling skill-dependency: gone.md"),
        ("MEDIUM", "dangling skill-dependency: scripts/gone.py"),
    ]
    assert "built-in" in report["findings"][3]["fix"].lower()
    assert sorted((f["file"], f["line"]) for f in report["findings"][5:]) == [(str(skill), 2), (str(skill), 3)]
    assert report["summary"] == {"CRITICAL": 0, "HIGH": 2, "MEDIUM": 4, "LOW": 1, "INFO": 0}


def test_compound_commands_are_info_and_never_dangling(tree):
    tree.commands("true && /gone/a.sh", "/gone/b.sh | /gone/c.sh")

    report = tree.run()

    assert sorted(_rows(report)) == [("INFO", f"could not verify hook-script: /gone/{n}.sh") for n in "abc"]
    assert {f["fix"] for f in report["findings"]} == {UNRECOGNIZED}
    assert report["summary"]["INFO"] == 3


def test_clean_config_has_no_findings(tree):
    root = tree.plugin_root("plug", {"mcpServers": {"srv": {"command": "x"}}})
    tree.manifest({"plug@mk": [{"installPath": str(root)}]})
    tree.write(tree.home / ".claude.json", {"mcpServers": {"my.db": {"command": "x"}}})
    tree.write(root / "skills" / "ps" / "SKILL.md", "x")
    tree.write(root / "commands" / "pc.md", "x")
    tree.write(tree.config / "skills" / "folderx" / "SKILL.md", "---\nname: fancy\n---\n")
    tree.write(tree.config / "skills" / "synced" / "acct" / "syn" / "SKILL.md", "x")
    tree.write(tree.project / ".claude" / "skills" / "proj" / "SKILL.md", "x")
    tree.write(tree.config / "commands" / "git" / "commit.md", "x")
    tree.write(tree.project / ".claude" / "commands" / "ship.md", "x")
    tree.skill(_deps("`scripts/a.py`"))
    tree.write(tree.config / "skills" / "demo" / "scripts" / "a.py", "x")
    hook = tree.write(tree.config / "h.sh", "x")
    names = ["folderx", "fancy", "syn", "proj", "git:commit", "commit", "ship",
             "ps", "plug:ps", "pc", "plug:pc", "plug:*"]
    hooks = _matchers("mcp__my_db__q", "mcp__plugin_plug_srv__q")
    hooks["hooks"]["PreToolUse"][0]["hooks"] = [{"command": str(hook)}]
    tree.settings({**hooks, **_perms(*names), "enabledPlugins": {"plug@mk": True}})

    report = tree.run()

    assert report["findings"] == []
    # names, plus one hook script, two matchers, one enabled plugin and one dependency
    assert report["scanned"]["pointers"] == len(names) + 5
    assert set(report["summary"].values()) == {0}


def test_dev_local_and_memory_pointers_are_not_enumerated(tree):
    tree.commands("/gone/dev/local/x.sh", "/h/.claude/projects/p/memory/a.sh")
    tree.skill(_deps("`./dev/local/a.md`", "[m](MEMORY.md)"))

    report = tree.run()

    assert (report["findings"], report["scanned"]["pointers"]) == ([], 0)


def test_project_dir_equal_to_home_reports_each_dangler_once(tree):
    tree.commands("/gone/a.sh")

    report = references.run(tree.config, tree.home)

    assert _titles(report) == ["dangling hook-script: /gone/a.sh"]


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("- `scripts/x` from `other-skill`", "INFO"),
        ("- `references/x` of\n  the `other` skill", "INFO"),
        ("`assets/x` belongs to\n`other`.", "INFO"),
        ("- `scripts/x`\n- run `other`", "MEDIUM"),
        ("`reference/x`.\n\nSee `other`.", "MEDIUM"),
        ("- `scripts/x` via `python3 other`", "MEDIUM"),
        ("- `./scripts/x` from `other`", "MEDIUM"),
        ("- [x](scripts/x) from `other`", "MEDIUM"),
        ("1. `scripts/x`\n2. run `other`", "MEDIUM"),
        ("1) `scripts/x`\n2) run `other`", "MEDIUM"),
        ("+ `scripts/x`\n+ run `other`", "MEDIUM"),
        ("- `scripts/x` after `/clear`", "INFO"),
    ],
)
def test_bare_folder_path_next_to_another_word_may_belong_to_another_skill(tree, body, expected):
    tree.skill(f"## Dependencies\n{body}\n")

    report = tree.run()

    assert [f["severity"] for f in report["findings"]] == [expected]


def test_two_missing_paths_in_one_item_are_both_dangling(tree):
    tree.skill(_deps("`scripts/a` and `scripts/b`"))

    assert _titles(tree.run()) == [f"dangling skill-dependency: scripts/{n}" for n in "ab"]


def test_plugin_skill_dependencies_are_not_checked(tree):
    root = tree.plugin_root("plug")
    tree.manifest({"plug@mk": [{"installPath": str(root)}]})
    tree.write(root / "skills" / "ps" / "SKILL.md", _deps("`scripts/gone`"))

    assert tree.run()["findings"] == []


# run: plugins and MCP sources


@pytest.mark.parametrize("wrap", [True, False])
def test_plugin_server_names_come_from_mcp_json_and_plugin_json(tree, wrap):
    servers = {"my.srv": {"command": "x"}}
    first = tree.plugin_root("one")
    tree.write(first / ".mcp.json", {"mcpServers": servers} if wrap else servers)
    tree.plugin_root("two", {"mcpServers": {"inline": {"command": "x"}}})
    # the second record has no installPath: its root comes from the version
    tree.manifest({"one@mk": [{"installPath": str(first)}], "two@mk": {"version": "1.0"}})
    tree.settings(_matchers("mcp__plugin_one_my_srv__a", "mcp__plugin_two_inline", "mcp__inline__a"))

    report = tree.run()

    assert _rows(report) == [("MEDIUM", "dangling mcp-matcher: inline")]


def test_every_install_record_of_a_plugin_contributes_skills_and_servers(tree):
    roots = [tree.plugin_root("plug", version=v) for v in ("1.0", "2.0")]
    for root, name in zip(roots, ("old", "new")):
        tree.write(root / "skills" / name / "SKILL.md", "x")
        tree.write(root / ".mcp.json", {name: {"command": "x"}})
    tree.manifest({"plug@mk": [{"installPath": str(root)} for root in roots]})
    matchers = _matchers("mcp__plugin_plug_old__a", "mcp__plugin_plug_new__a")
    tree.settings({**matchers, **_perms("plug:old", "plug:new", "plug:none")})

    assert _rows(tree.run()) == [("LOW", "dangling skill-permission: plug:none")]


def _plugin_pointers(tree):
    """Settings with one pointer per plugin-dependent kind; returns their unverified titles, sorted."""
    tree.settings({**_matchers("mcp__ghost"), **_perms("absent"), "enabledPlugins": {"nope@mk": True}})
    return [f"could not verify {t}" for t in ("enabled-plugin: nope@mk", "mcp-matcher: ghost",
                                              "skill-permission: absent")]


@pytest.mark.parametrize(
    "manifest",
    [
        "{broken",
        "[]",
        {"plugins": []},
        {"plugins": {"ok@mk": [{"version": "1"}], "bad@mk": []}},
        {"plugins": {"bad@mk": "x"}},
        {"plugins": {"bad@mk": ["x"]}},
        {"plugins": {"bad@mk": [{}]}},
        {"plugins": {"bad@mk": [{"installPath": ""}]}},
        {"plugins": {"bad@mk": [{"installPath": 3}]}},
        {"plugins": {"bad@mk": [{"version": 3}]}},
    ],
)
def test_invalid_manifest_gives_one_input_finding_and_no_dangling(tree, manifest):
    path = tree.write(tree.config / "plugins" / "installed_plugins.json", manifest)
    tree.plugin_root("ok", version="1")
    unverified = _plugin_pointers(tree)

    report = tree.run()

    first = report["findings"][0]
    assert (first["severity"], first["title"], first["file"]) == ("HIGH", UNPARSEABLE, str(path))
    assert first["audit"] == "references"
    assert sorted(f["title"] for f in report["findings"][1:]) == unverified
    assert {f["severity"] for f in report["findings"][1:]} == {"INFO"}


@UNPRIVILEGED
def test_unreadable_manifest_reports_could_not_verify(tree):
    path = tree.manifest({})
    path.chmod(0)
    unverified = _plugin_pointers(tree)

    report = tree.run()

    assert _titles(report) == sorted([UNPARSEABLE, *unverified])


def test_missing_manifest_is_silent_and_unverified(tree):
    tree.settings({"enabledPlugins": {"nope@mk": True}, **_perms("absent")})

    assert sorted(_rows(tree.run())) == [
        ("INFO", "could not verify enabled-plugin: nope@mk"),
        ("INFO", "could not verify skill-permission: absent"),
    ]


def test_missing_plugin_root_marks_both_inventories_incomplete(tree, tmp_path):
    tree.manifest({"plug@mk": [{"installPath": str(tmp_path / "gone-root")}]})
    tree.settings({**_matchers("mcp__ghost"), **_perms("absent")})

    report = tree.run()

    assert _rows(report)[0] == ("HIGH", UNPARSEABLE)
    assert sorted(_rows(report)[1:]) == [
        ("INFO", "could not verify mcp-matcher: ghost"),
        ("INFO", "could not verify skill-permission: absent"),
    ]


@UNPRIVILEGED
def test_unlistable_plugin_cache_does_not_crash_or_flag_servers(tree):
    tree.plugin_root("plug")
    tree.manifest({"plug@mk": [{"version": "1.0"}]})
    tree.settings(_matchers("mcp__ghost"))
    cache = tree.config / "plugins" / "cache"
    cache.chmod(0)
    try:
        report = tree.run()
    finally:
        cache.chmod(0o755)

    assert ("HIGH", UNPARSEABLE) in _rows(report)
    assert ("INFO", "could not verify mcp-matcher: ghost") in _rows(report)
    assert "MEDIUM" not in [f["severity"] for f in report["findings"]]


@pytest.mark.parametrize(
    ("servers", "severity", "title"),
    [
        (["x"], "INFO", "mcpServers is not an inline object; not scanned"),
        ({"s": "x"}, "HIGH", "MCP server 's' is not an object; results incomplete"),
    ],
)
def test_malformed_servers_keep_their_finding_and_block_dangling(tree, servers, severity, title):
    tree.write(tree.home / ".claude.json", {"mcpServers": servers})
    tree.settings(_matchers("mcp__ghost"))

    report = tree.run()

    assert _rows(report) == [(severity, title), ("INFO", "could not verify mcp-matcher: ghost")]
    assert report["findings"][0]["audit"] == "references"


@pytest.mark.parametrize("payload", ["{broken", {"mcpServers": ["x"]}])
def test_malformed_plugin_mcp_file_blocks_dangling(tree, payload):
    root = tree.plugin_root("plug")
    tree.write(root / ".mcp.json", payload)
    tree.manifest({"plug@mk": [{"installPath": str(root)}]})
    tree.settings(_matchers("mcp__ghost"))

    rows = _rows(tree.run())

    assert rows[-1] == ("INFO", "could not verify mcp-matcher: ghost")
    assert "MEDIUM" not in [severity for severity, _ in rows]


# run: incomplete skill inventory


def _with_absent_permission(tree):
    tree.manifest({})
    tree.settings(_perms("absent"))


def _assert_skill_unverified(report):
    assert _rows(report) == [("HIGH", UNPARSEABLE), ("INFO", "could not verify skill-permission: absent")]


def test_budget_hit_gives_no_dangling_permission(tree, monkeypatch):
    _with_absent_permission(tree)
    for name in ("a", "b", "c"):
        tree.skill("x", name=name)
    assert _rows(tree.run()) == [("LOW", "dangling skill-permission: absent")]

    monkeypatch.setattr(references, "MAX_ENTRIES", 1)

    _assert_skill_unverified(tree.run())


@UNPRIVILEGED
def test_unreadable_skill_file_gives_no_dangling_permission(tree):
    _with_absent_permission(tree)
    tree.skill("x").chmod(0)

    _assert_skill_unverified(tree.run())


def test_third_level_command_folder_gives_no_dangling_permission(tree):
    _with_absent_permission(tree)
    tree.write(tree.config / "commands" / "a" / "b" / "c.md", "x")

    _assert_skill_unverified(tree.run())


# run: installed names, lines, byte limit and odd paths


def _plug(tree, plugin_json=None):
    root = tree.plugin_root("plug", plugin_json)
    tree.manifest({"plug@mk": [{"installPath": str(root)}]})
    return root


def test_unparseable_settings_file_blocks_a_dangling_matcher(tree):
    tree.manifest({})
    tree.settings(_matchers("mcp__ghost"))
    broken = tree.write(tree.config / "settings.local.json", "{")

    report = tree.run()

    assert _rows(report) == [("HIGH", UNPARSEABLE), ("INFO", "could not verify mcp-matcher: ghost")]
    assert report["findings"][0]["file"] == str(broken)


def test_folder_without_skill_file_is_not_an_installed_skill(tree):
    root = _plug(tree)
    for folder in (tree.config / "skills" / "empty", root / "skills" / "hollow", root / "skills" / "synced"):
        tree.write(folder / "notes.md", "x")
    tree.write(tree.config / "skills" / "synced" / "acct" / "syn" / "SKILL.md", "x")
    gone = ["empty", "hollow", "plug:hollow", "plug:synced", "synced"]
    tree.settings(_perms("syn", *gone))

    assert sorted(_rows(tree.run())) == [("LOW", f"dangling skill-permission: {n}") for n in gone]


def test_plugin_skill_resolves_by_frontmatter_name_and_folder(tree):
    root = _plug(tree)
    tree.write(root / "skills" / "folder" / "SKILL.md", "---\nname: fancy\n---\n")
    tree.settings(_perms("plug:fancy", "fancy", "plug:folder", "folder", "plug:nope"))

    assert _rows(tree.run()) == [("LOW", "dangling skill-permission: plug:nope")]


@UNPRIVILEGED
def test_unreadable_plugin_skill_file_gives_no_dangling_permission(tree):
    root = _plug(tree)
    tree.write(root / "skills" / "ps" / "SKILL.md", "x").chmod(0)
    tree.settings(_perms("absent"))

    _assert_skill_unverified(tree.run())


def test_plugin_command_in_a_folder_resolves_as_folder_colon_name(tree):
    root = _plug(tree)
    tree.write(root / "commands" / "git" / "commit.md", "x")
    tree.settings(_perms("plug:git:commit", "git:commit", "plug:hg:commit"))

    assert _rows(tree.run()) == [("LOW", "dangling skill-permission: plug:hg:commit")]


@pytest.mark.parametrize(
    "target", ["$HOME_DIR/x.sh", "$CLAUDE_CONFIG_DIRS/x.sh", "$CLAUDE_PROJECT_DIR2/x.sh"]
)
def test_longer_variable_name_is_not_expanded(tree, target):
    assert _status(_env(tree), "hook-script", target) == "unverified"


def test_dependency_line_is_the_line_that_holds_the_target(tree):
    skill = tree.skill(
        "## Dependencies\n"
        "- the first line of an item\n"
        "  continues with `scripts/gone.py`\n"
        "\n"
        "A paragraph starts here\n"
        "and links [x](gone.md).\n"
    )

    found = {f["title"]: (f["file"], f["line"]) for f in tree.run()["findings"]}

    assert found == {
        "dangling skill-dependency: scripts/gone.py": (str(skill), 3),
        "dangling skill-dependency: gone.md": (str(skill), 6),
    }


def test_oversized_manifest_leaves_plugin_pointers_unverified(tree, monkeypatch):
    path = tree.write(tree.config / "plugins" / "installed_plugins.json", {"plugins": {}, "pad": "x" * 5000})
    unverified = _plugin_pointers(tree)
    monkeypatch.setattr(references, "MAX_FILE_BYTES", 2000)

    report = tree.run()

    assert _titles(report) == sorted([UNPARSEABLE, *unverified])
    assert report["findings"][0]["file"] == str(path)


@pytest.mark.parametrize(
    ("name", "settings", "title"),
    [
        (".mcp.json", _matchers("mcp__ghost"), "mcp-matcher: ghost"),
        (".claude-plugin/plugin.json", _perms("plug:gone"), "skill-permission: plug:gone"),
    ],
)
def test_oversized_plugin_file_blocks_dangling(tree, monkeypatch, name, settings, title):
    # valid content, so that the size is the only defect
    path = tree.write(_plug(tree) / name, {"mcpServers": {}, "description": "x" * 5000})
    tree.settings(settings)
    monkeypatch.setattr(references, "MAX_FILE_BYTES", 2000)

    report = tree.run()

    assert _rows(report) == [("HIGH", UNPARSEABLE), ("INFO", f"could not verify {title}")]
    assert report["findings"][0]["file"] == str(path)


@pytest.mark.parametrize("kind", ["hook-script", "skill-dependency"])
def test_existing_path_with_percent_is_ok(tree, tmp_path, kind):
    path = tree.write(tmp_path / "a%20b.sh", "x")

    assert _status(_env(tree), kind, str(path), base=tmp_path) == "ok"


def test_missing_hook_script_with_percent_is_dangling(tree, tmp_path):
    assert _status(_env(tree), "hook-script", str(tmp_path / "gone%20.sh")) == "dangling"


# CLI


def _cli(tree, *args, cwd=None, **env):
    environ = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
    environ.update({"HOME": str(tree.home), "PYTHONDONTWRITEBYTECODE": "1", **env})
    done = subprocess.run(
        [sys.executable, str(SCRIPT), *args], cwd=cwd or tree.project, env=environ,
        capture_output=True, text=True, timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_cli_reads_the_passed_dirs_and_writes_nothing(tree, tmp_path):
    config, project = tmp_path / "cfg", tmp_path / "proj"
    tree.write(config / "settings.json", _perms("from-config"))
    tree.write(project / ".claude" / "settings.json", {"enabledPlugins": {"p@mk": True}})
    before = {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*")}

    report = _cli(tree, "--config-dir", str(config), "--project-dir", str(project))

    assert report["scanned"] == {"config_dir": str(config), "project_dir": str(project), "pointers": 2}
    assert _titles(report) == [
        "could not verify enabled-plugin: p@mk",
        "could not verify skill-permission: from-config",
    ]
    assert {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*")} == before


def test_cli_defaults_to_the_claude_config_dir_and_cwd(tree, tmp_path):
    tree.commands("/gone/home.sh")
    other = tmp_path / "other"
    tree.write(other / "settings.json", {"enabledPlugins": {"env@mk": True}})

    default = _cli(tree)
    overridden = _cli(tree, cwd=tmp_path, CLAUDE_CONFIG_DIR=str(other))

    assert default["scanned"]["config_dir"] == str(tree.config)
    assert Path(default["scanned"]["project_dir"]).resolve() == tree.project.resolve()
    assert _titles(default) == ["dangling hook-script: /gone/home.sh"]
    assert overridden["scanned"]["config_dir"] == str(other)
    assert Path(overridden["scanned"]["project_dir"]).resolve() == tmp_path.resolve()
    assert _titles(overridden) == ["could not verify enabled-plugin: env@mk"]
