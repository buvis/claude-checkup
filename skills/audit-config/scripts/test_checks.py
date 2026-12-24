"""Tests for the audit-config check modules. Secrets here are synthetic."""

import json
import os

import pytest
from checks_hooks import check_hooks, flatten_hooks, resolve_executable
from checks_permissions import (
    check_permissions,
    check_unused_permissions,
    classify_permission,
)
from checks_security import (
    check_mcp,
    check_secrets,
    check_settings_env,
    find_secret,
    iter_mcp_sources,
)
from checks_settings import check_settings

# --- permissions ---


def test_classify_unrestricted_is_critical():
    assert classify_permission("Bash(*)")[0] == "CRITICAL"
    assert classify_permission("Write(**)")[0] == "CRITICAL"


def test_classify_resolves_read_git_to_medium():
    # The old skill graded Read(~/git/**) at both HIGH and MEDIUM; we pick MEDIUM.
    assert classify_permission("Read(~/git/**)")[0] == "MEDIUM"


def test_classify_bounded_and_narrow():
    assert classify_permission("Bash(npm:*)")[0] == "MEDIUM"
    assert classify_permission("Grep(*)")[0] == "LOW"
    assert classify_permission("mcp__serena__*")[0] == "HIGH"


def test_classify_sensitive_path_is_high():
    assert classify_permission("Read(~/.ssh/**)")[0] == "HIGH"


def test_classify_broad_write_and_webfetch():
    assert classify_permission("Write(./**)")[0] == "HIGH"
    assert classify_permission("WebFetch(*)")[0] == "MEDIUM"


def test_classify_broad_write_with_path_prefix_is_high():
    # regression: a write grant spanning all repos must not fall through to LOW
    assert classify_permission("Edit(~/git/**)")[0] == "HIGH"
    assert classify_permission("Write(~/git/**)")[0] == "HIGH"


def test_classify_scoped_write_is_not_high():
    # the inverse regression: a deliberately scoped write must NOT be flagged HIGH
    assert classify_permission("Write(./docs/dev/project-management/**)")[0] == "LOW"
    assert classify_permission("Write(~/git/**/docs/dev/project-management/**)")[0] == "LOW"


def test_classify_root_wildcard_is_high():
    assert classify_permission("Edit(/*)")[0] == "HIGH"
    assert classify_permission("Bash(/*)")[0] == "HIGH"


def test_classify_destructive_bash_high_benign_medium():
    assert classify_permission("Bash(docker:*)")[0] == "HIGH"
    assert classify_permission("Bash(git push:*)")[0] == "HIGH"
    assert classify_permission("Bash(npm:*)")[0] == "MEDIUM"


def test_check_permissions_flags_critical_and_missing_deny():
    raw = '{\n  "permissions": {\n    "allow": ["Bash(*)"]\n  }\n}'
    settings = json.loads(raw)
    findings = check_permissions(settings, "global", raw)
    titles = [f.title for f in findings]
    assert any("unrestricted" in t for t in titles)
    assert any("no deny list" in t for t in titles)
    crit = next(f for f in findings if "unrestricted" in f.title)
    assert crit.line == 3  # resolved from raw text, never None


def test_check_permissions_flags_deny_override():
    raw = '{"permissions": {"allow": ["Bash(rm:*)"], "deny": ["Bash(rm:*)"]}}'
    findings = check_permissions(json.loads(raw), "global", raw)
    assert any(f.severity == "CRITICAL" and "denied" in f.title for f in findings)


def test_unused_permissions_without_telemetry_is_info_not_removal(tmp_path):
    findings = check_unused_permissions(["Bash(git:*)"], tmp_path)
    assert len(findings) == 1
    assert findings[0].severity == "INFO"
    assert "cannot determine" in findings[0].title


def test_unused_permissions_with_telemetry_flags_unobserved(tmp_path):
    (tmp_path / "instincts").mkdir()
    (tmp_path / "instincts" / "projects.json").write_text("{}")  # telemetry present
    obs = tmp_path / "instincts" / "projects" / "p1"
    obs.mkdir(parents=True)
    (obs / "observations.jsonl").write_text(json.dumps({"tool": "Bash"}) + "\n")
    findings = check_unused_permissions(["Bash(git:*)", "Edit(./src/**)"], tmp_path)
    titles = [f.title for f in findings]
    assert any("Edit(./src/**)" in t for t in titles)  # never observed
    assert not any("Bash(git:*)" in t for t in titles)  # Bash was observed


# --- hooks ---


def test_flatten_includes_all_event_types():
    settings = {
        "hooks": {
            "PreToolUse": [{"matcher": "Edit", "hooks": [{"type": "command", "command": "a"}]}],
            "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "b"}]}],
        }
    }
    events = {h["event"] for h in flatten_hooks(settings)}
    assert events == {"PreToolUse", "UserPromptSubmit"}


def test_resolve_executable_expands_claude_dir(tmp_path):
    got = resolve_executable("bash ~/.claude/hooks/x.sh", tmp_path)
    assert got == tmp_path / "hooks" / "x.sh"


def test_flatten_hooks_skips_non_dict_entries():
    # a malformed settings.json must not crash the audit
    out = flatten_hooks({"hooks": {"PreToolUse": ["junk", {"hooks": [{"command": "ok"}]}]}})
    assert out == [{"event": "PreToolUse", "matcher": "all", "command": "ok", "timeout": None}]


def test_check_hooks_scans_script_body_for_suppression(tmp_path):
    (tmp_path / "hooks").mkdir()
    script = tmp_path / "hooks" / "h.sh"
    script.write_text("#!/bin/bash\nrun_thing 2>/dev/null\n")
    os.chmod(script, 0o755)
    settings = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "bash ~/.claude/hooks/h.sh"}]}]}}
    findings = check_hooks(settings, "global", tmp_path)
    assert any("hook script suppresses stderr" in f.title for f in findings)


def test_check_hooks_flags_missing_script(tmp_path):
    settings = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "bash ~/.claude/hooks/ghost.sh"}]}]}}
    findings = check_hooks(settings, "global", tmp_path)
    assert any(f.severity == "CRITICAL" and "not found" in f.title for f in findings)


def test_check_hooks_flags_non_executable_shell_script(tmp_path):
    (tmp_path / "hooks").mkdir()
    script = tmp_path / "hooks" / "x.sh"
    script.write_text("#!/bin/bash\necho hi\n")
    os.chmod(script, 0o644)
    settings = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "bash ~/.claude/hooks/x.sh"}]}]}}
    findings = check_hooks(settings, "global", tmp_path)
    assert any(f.severity == "HIGH" and "not executable" in f.title for f in findings)


def test_check_hooks_flags_injection_and_perf(tmp_path):
    settings = {
        "hooks": {
            "PreToolUse": [{"hooks": [{"type": "command", "command": "process ${tool_input}", "timeout": 30}]}],
        }
    }
    findings = check_hooks(settings, "global", tmp_path)
    sev_titles = [(f.severity, f.title) for f in findings]
    assert any(s == "HIGH" and "interpolation" in t for s, t in sev_titles)
    assert any(s == "MEDIUM" and "high timeout" in t for s, t in sev_titles)


# --- settings ---


def test_settings_unknown_key_and_dup_mcp_and_deny_override():
    global_eff = {
        "mcpServers": {"shared": {"command": "x"}},
        "permissions": {"deny": ["Bash(rm:*)"]},
    }
    overlay = {
        "typo_key": 1,
        "mcpServers": {"shared": {"command": "x"}},  # identical -> no-op LOW
        "permissions": {"allow": ["Bash(rm:*)"]},  # circumvents deny -> CRITICAL
    }
    findings = check_settings(global_eff, [("project", overlay)])
    assert any(f.severity == "INFO" and "unknown settings key" in f.title for f in findings)
    assert any(f.severity == "LOW" and "duplicates global" in f.title for f in findings)
    assert any(f.severity == "CRITICAL" and "global denies" in f.title for f in findings)


def test_settings_divergent_mcp_is_medium():
    global_eff = {"mcpServers": {"s": {"command": "a"}}}
    overlay = {"mcpServers": {"s": {"command": "b"}}}
    findings = check_settings(global_eff, [("project", overlay)])
    assert any(f.severity == "MEDIUM" and "diverges" in f.title for f in findings)


RECENT_KEYS = [
    "agentPushNotifEnabled",
    "autoMode",
    "skillListingBudgetFraction",
    "skipAutoPermissionPrompt",
    "statusLine",
    "outputStyle",
    "modelSettings",
    "feedbackDrafts",
    "skipWorkflowUsageWarning",
    "fastMode",
]


def _unknown_key_findings(global_eff, overlays):
    findings = check_settings(global_eff, overlays)
    return [f for f in findings if "unknown settings key" in f.title]


def test_settings_recent_keys_are_known_in_global_and_overlay():
    settings = dict.fromkeys(RECENT_KEYS, True)
    assert _unknown_key_findings(settings, []) == []
    assert _unknown_key_findings({}, [("project", settings)]) == []


@pytest.mark.parametrize("key", ["typo_key", "fastModes", "statusline", "autoMod"])
def test_settings_unknown_global_key_is_one_info_finding(key):
    findings = check_settings({"fastMode": True, key: 1, "statusLine": {}}, [])
    assert [(f.severity, f.title, f.fix) for f in findings] == [
        (
            "INFO",
            f"unknown settings key '{key}' in global (typo, or newer than this audit?)",
            "Check the spelling; no action if Claude Code recognizes the key",
        )
    ]


def test_settings_each_unknown_key_is_reported_under_its_own_label():
    overlays = [("project", {"bogus_b": 1, "bogus_c": 2}), ("local", {"bogus_d": 3})]
    findings = check_settings({"bogus_a": 1}, overlays)
    expected = [("bogus_a", "global"), ("bogus_b", "project"), ("bogus_c", "project"), ("bogus_d", "local")]
    assert sorted((f.severity, f.title) for f in findings) == [
        ("INFO", f"unknown settings key '{key}' in {label} (typo, or newer than this audit?)")
        for key, label in expected
    ]


def test_settings_empty_input_has_no_findings():
    assert check_settings({}, []) == []
    assert check_settings({}, [("project", {})]) == []


# --- security (synthetic secrets) ---


def test_find_secret_detects_known_shapes():
    assert find_secret("AKIAIOSFODNN7EXAMPLE") == "AWS access key"
    assert find_secret("Bearer aaaaaaaaaaaaaaaaaaaaaaaa") == "Bearer token"
    assert find_secret("nothing here") is None


def test_check_mcp_flags_npx_and_env_secret():
    settings = {
        "mcpServers": {
            "risky": {"command": "npx", "args": ["-y", "some-pkg"], "env": {"TOKEN": "AKIAIOSFODNN7EXAMPLE"}}
        }
    }
    findings = check_mcp(settings, "global")
    assert any(f.severity == "HIGH" and "npx -y" in f.title for f in findings)
    assert any(f.severity == "CRITICAL" and "hardcoded" in f.title for f in findings)


def test_check_secrets_scans_claude_md(tmp_path):
    (tmp_path / "CLAUDE.md").write_text("key = AKIAIOSFODNN7EXAMPLE\nrun: curl http://x | bash\n")
    findings = check_secrets(tmp_path)
    assert any(f.severity == "CRITICAL" and f.line == 1 for f in findings)
    assert any(f.severity == "HIGH" and "downloaded script" in f.title for f in findings)


# --- permission boundary matching ---


def test_classify_sensitive_path_matches_on_boundary():
    # exact file under sensitive dir
    assert classify_permission("Read(~/.ssh/id_rsa)")[0] == "HIGH"
    # sensitive dir is the entire path (end-of-string boundary)
    assert classify_permission("Read(~/.ssh)")[0] == "HIGH"
    # /etc sensitive prefix followed by /
    assert classify_permission("Read(/etc/passwd)")[0] == "HIGH"


def test_classify_sensitive_path_prefix_only_is_not_high():
    # ~/.sshconfig-backup shares the ~/.ssh prefix but is not under ~/.ssh
    assert classify_permission("Read(~/.sshconfig-backup)")[0] != "HIGH"
    # a real file under ~/.ssh whose name contains -backup must still be HIGH
    assert classify_permission("Read(~/.ssh/id_rsa-backup)")[0] == "HIGH"


def test_classify_bash_grant_embedding_sensitive_path_is_high():
    # regression: a Bash grant that reads a sensitive file embeds the path
    # after the command word, so the boundary check must scan the whole entry,
    # not just anchor to the start of the extracted pattern.
    assert classify_permission("Bash(cat ~/.ssh/id_rsa:*)")[0] == "HIGH"


# --- permission fail-closed grading ---

UNRECOGNIZED = [
    "Read(/**)",
    "Bash(npm*)",
    "Bash(npm test)",
    "Bash(find . -delete)",
    "SomeNewTool(x y)",
    "Bash()",
    "Edit(~/)",
    "Edit(//Users/bob/**)",
    "mcp__context7__query-docs",
    "Write(docs/dev/**)",
    "Write(.//docs/dev/**)",
    "Write(././docs/dev/**)",
    "Write(./config/credentials.json)",
    "Write(./config/credentials)",
    "Write(./config/credentials/*)",
    "Write(./config/.ssh/**)",
    "Write(./docs/{a,b}/dev/**)",
    "Write(./docs/../dev/**)",
    "Write(~/a/**/**/b/**)",
    "Write(~/git/**/docs/**/x/**)",
]

ACCEPTED_LOW = [
    "Write(./docs/dev/project-management/**)",
    "Write(~/git/**/docs/dev/project-management/**)",
    "Edit(~/git/docs/**)",
    "Grep",
    "WebSearch",
]


def _findings_per_entry(allow):
    """Run check_permissions and group its findings by the allow entry's line."""
    settings = {"permissions": {"allow": allow, "deny": ["Bash(sudo:*)"]}}
    raw = json.dumps(settings, indent=2)
    findings = check_permissions(settings, "global", raw)
    first_entry_line = 4  # "{", "permissions", "allow" come first
    return {
        entry: [f for f in findings if f.line == first_entry_line + i]
        for i, entry in enumerate(allow)
    }


@pytest.mark.parametrize("entry", UNRECOGNIZED)
def test_classify_unrecognized_shape_is_info_for_manual_review(entry):
    assert classify_permission(entry) == (
        "INFO",
        f"unrecognized grant shape: {entry} - classifier cannot grade it",
        "Review manually; report the shape upstream if legitimate",
    )


def test_classify_trailing_newline_does_not_pass_as_low():
    assert classify_permission("Write(./a/b/**)\n")[0] == "INFO"


@pytest.mark.parametrize("entry", ACCEPTED_LOW)
def test_classify_scoped_or_search_grant_is_low(entry):
    assert classify_permission(entry)[0] == "LOW"


@pytest.mark.parametrize(
    ("entry", "severity"),
    [
        ("Bash", "CRITICAL"),
        ("Write", "CRITICAL"),
        ("Edit", "CRITICAL"),
        ("Read", "CRITICAL"),
        ("WebFetch", "MEDIUM"),
        ("Bash(*)", "CRITICAL"),
        ("Write(**)", "CRITICAL"),
        ("Bash(docker:*)", "HIGH"),
        ("Bash(git:*)", "HIGH"),
        ("Bash(npm:*)", "MEDIUM"),
    ],
)
def test_classify_grades_bare_tools_and_keeps_existing_grades(entry, severity):
    assert classify_permission(entry)[0] == severity


@pytest.mark.parametrize("entry", ["Bash(rm:*)", "Bash(rm -rf:*)", "Bash(dd:*)", "Bash(shred:*)"])
def test_classify_destructive_tool_grant_is_high(entry):
    severity, reason, _ = classify_permission(entry)
    assert severity == "HIGH"
    assert "destructive tool" in reason


@pytest.mark.parametrize("entry", ["Bash(rmdir:*)", "Bash(ddrescue:*)", "Bash(shredder:*)"])
def test_classify_tool_sharing_destructive_prefix_is_not_destructive(entry):
    severity, reason, _ = classify_permission(entry)
    assert severity == "MEDIUM"
    assert "destructive tool" not in reason


def test_check_permissions_reports_unrecognized_shapes_as_info():
    by_entry = _findings_per_entry(UNRECOGNIZED)
    for entry, findings in by_entry.items():
        assert [f.severity for f in findings] == ["INFO"], entry


def test_check_permissions_reports_bare_tools_and_drops_low_grants():
    reported = {"Bash": "CRITICAL", "Write": "CRITICAL", "Edit": "CRITICAL", "Read": "CRITICAL"}
    reported["WebFetch"] = "MEDIUM"
    # bare names go first so a line lookup cannot land on a longer grant
    by_entry = _findings_per_entry([*reported, *ACCEPTED_LOW])
    for entry in ACCEPTED_LOW:
        assert by_entry[entry] == [], entry
    for entry, severity in reported.items():
        assert [f.severity for f in by_entry[entry]] == [severity], entry


def test_bare_grant_line_points_at_allow_entry_not_hook_matcher():
    settings = {
        "hooks": {"PreToolUse": [{"matcher": "Bash"}]},
        "permissions": {"allow": ["Bash"], "deny": ["Bash(sudo:*)"]},
    }
    raw = json.dumps(settings, indent=2)
    entry_line = raw.splitlines().index('      "Bash"') + 1

    findings = check_permissions(settings, "global", raw)

    assert [f.line for f in findings] == [entry_line]


def test_check_permissions_with_empty_allow_list_reports_no_grants():
    settings = {"permissions": {"allow": [], "deny": ["Bash(sudo:*)"]}}
    findings = check_permissions(settings, "global", json.dumps(settings))
    assert findings == []


# --- MCP definition sources ---


@pytest.fixture
def home(tmp_path, monkeypatch):
    """Point HOME into the fixture tree so no test reads the real ~/.claude.json."""
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    return path


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())


def _servers(name):
    return {name: {"command": f"{name}-cmd"}}


def _mcp(name):
    return {"mcpServers": _servers(name)}


def _plugin_manifest(config, key, version):
    name, marketplace = key.split("@")
    cache = config / "plugins" / "cache" / marketplace / name / version
    return cache / ".claude-plugin" / "plugin.json"


def _install(config, versions):
    records = {key: [{"version": version}] for key, version in versions.items()}
    _write(config / "plugins" / "installed_plugins.json", {"version": 2, "plugins": records})


def _scan(config, project):
    problems = []
    return list(iter_mcp_sources(config, project, problems)), problems


def _problem_fields(problems):
    return [(f.severity, f.title, f.fix, f.file, f.line, f.audit) for f in problems]


def _unparseable(path):
    title = "audit input unparseable; results incomplete"
    return ("HIGH", title, "Repair the file, then re-run the audit", str(path), None, "config")


def _file_sources(config, project):
    return [
        config / "settings.json",
        config / "settings.local.json",
        project / ".claude" / "settings.json",
        project / ".claude" / "settings.local.json",
        config / ".claude.json",
        project / ".mcp.json",
        _plugin_manifest(config, "alpha@market-a", "2.0.0"),
    ]


def test_mcp_sources_yields_every_source_once_in_order(tmp_path, home):
    config, project = tmp_path / "claude", tmp_path / "repo"
    _write(config / "settings.json", _mcp("g"))
    _write(config / "settings.local.json", _mcp("gl"))
    _write(project / ".claude" / "settings.json", _mcp("p"))
    _write(project / ".claude" / "settings.local.json", _mcp("pl"))
    projects = {"/work/zeta": _mcp("z"), "/work/alpha": _mcp("a")}
    _write(config / ".claude.json", {**_mcp("top"), "projects": projects})
    _write(home / ".claude.json", _mcp("home-decoy"))
    _write(project / ".mcp.json", _mcp("dotmcp"))
    _install(config, {"alpha@market-a": "2.0.0", "beta@market-b": "0.3.0"})
    _write(_plugin_manifest(config, "alpha@market-a", "1.0.0"), _mcp("stale-old"))
    _write(_plugin_manifest(config, "alpha@market-a", "2.0.0"), _mcp("alpha"))
    _write(_plugin_manifest(config, "alpha@market-a", "3.0.0"), _mcp("stale-new"))
    _write(_plugin_manifest(config, "beta@market-b", "0.3.0"), _mcp("beta"))
    _write(_plugin_manifest(config, "alpha@market-b", "2.0.0"), _mcp("orphan"))

    found, problems = _scan(config, project)

    assert found == [
        ("global settings.json", _servers("g")),
        ("global settings.local.json", _servers("gl")),
        ("project .claude/settings.json", _servers("p")),
        ("project .claude/settings.local.json", _servers("pl")),
        (".claude.json", _servers("top")),
        (".claude.json projects[/work/alpha]", _servers("a")),
        (".claude.json projects[/work/zeta]", _servers("z")),
        ("project .mcp.json", _servers("dotmcp")),
        ("plugin:alpha@market-a", _servers("alpha")),
        ("plugin:beta@market-b", _servers("beta")),
    ]
    assert problems == []


@pytest.mark.parametrize(
    ("config_parts", "expected"),
    [
        (("home", ".claude"), "in-home"),
        (("elsewhere", ".claude"), "in-config"),
        (("home", ".claude-work"), "in-config"),
    ],
)
def test_mcp_sources_locates_claude_json_by_config_dir(tmp_path, home, config_parts, expected):
    config = tmp_path.joinpath(*config_parts)
    _write(config / ".claude.json", _mcp("in-config"))
    _write(home / ".claude.json", _mcp("in-home"))

    found, problems = _scan(config, tmp_path / "repo")

    assert found == [(".claude.json", _servers(expected))]
    assert problems == []


def test_mcp_sources_missing_files_are_silent(tmp_path, home):
    not_a_dir = tmp_path / "plain-file"
    not_a_dir.write_text("x")

    assert _scan(tmp_path / "absent", tmp_path / "absent") == ([], [])
    assert _scan(not_a_dir, not_a_dir) == ([], [])


def test_mcp_sources_empty_or_absent_servers_yield_nothing(tmp_path, home):
    config, project = tmp_path / "claude", tmp_path / "repo"
    _write(config / "settings.json", {"mcpServers": {}})
    _write(config / "settings.local.json", {"mcpServers": None})
    _write(project / ".claude" / "settings.json", {})
    _write(config / ".claude.json", {"mcpServers": {}, "projects": {"/w": {"mcpServers": {}}}})
    _write(project / ".mcp.json", {"mcpServers": None})
    _write(_plugin_manifest(config, "alpha@market-a", "2.0.0"), _mcp("no-install-manifest"))

    assert _scan(config, project) == ([], [])


def test_mcp_sources_reports_every_unparseable_file_and_keeps_appending(tmp_path, home):
    config, project = tmp_path / "claude", tmp_path / "repo"
    _install(config, {"alpha@market-a": "2.0.0"})
    paths = _file_sources(config, project)
    for path in paths:
        _write(path, b"{not json")
    problems = ["earlier"]

    assert list(iter_mcp_sources(config, project, problems)) == []
    assert problems[0] == "earlier"
    assert sorted(_problem_fields(problems[1:]), key=str) == sorted(map(_unparseable, paths), key=str)


@pytest.mark.parametrize("content", [b"{not json", b"\xff\xfe\x00", b"", b"[1]", b'"text"', b"null", None])
@pytest.mark.parametrize("index", range(7))
def test_mcp_sources_surfaces_bad_source_without_losing_others(tmp_path, home, index, content):
    config, project = tmp_path / "claude", tmp_path / "repo"
    _install(config, {"alpha@market-a": "2.0.0"})
    paths = _file_sources(config, project)
    for i, path in enumerate(paths):
        _write(path, _mcp(f"s{i}"))
    bad = paths[index]
    if content is None:  # exists but cannot be read as a file
        bad.unlink()
        bad.mkdir()
    else:
        bad.write_bytes(content)

    found, problems = _scan(config, project)

    assert [servers for _, servers in found] == [_servers(f"s{i}") for i in range(7) if i != index]
    assert _problem_fields(problems) == [_unparseable(bad)]


def test_mcp_sources_reports_a_shared_bad_path_once(tmp_path, home):
    project = tmp_path / "repo"
    config = project / ".claude"  # global and project settings are the same files
    _write(config / "settings.json", b"{not json")
    _write(config / "settings.local.json", b"[]")

    _, problems = _scan(config, project)

    assert sorted(f.file for f in problems) == [
        str(config / "settings.json"),
        str(config / "settings.local.json"),
    ]


@pytest.mark.parametrize(
    "content",
    [b"{not json", b"\xff\xfe\x00", b"[]", b'{"plugins": []}', b'{"plugins": "x"}', b'{"plugins": null}'],
)
def test_mcp_sources_bad_install_manifest_is_reported_and_skips_plugins(tmp_path, home, content):
    config = tmp_path / "claude"
    _write(config / "settings.json", _mcp("g"))
    _write(_plugin_manifest(config, "alpha@market-a", "2.0.0"), _mcp("alpha"))
    manifest = config / "plugins" / "installed_plugins.json"
    _write(manifest, content)

    found, problems = _scan(config, tmp_path / "repo")

    assert found == [("global settings.json", _servers("g"))]
    assert _problem_fields(problems) == [_unparseable(manifest)]


def test_mcp_sources_install_manifest_without_plugins_key_is_silent(tmp_path, home):
    config = tmp_path / "claude"
    _write(config / "plugins" / "installed_plugins.json", {"version": 2})
    _write(_plugin_manifest(config, "alpha@market-a", "2.0.0"), _mcp("alpha"))

    assert _scan(config, tmp_path / "repo") == ([], [])


@pytest.mark.parametrize("bad", ["text", ["a"], 7, None])
def test_mcp_sources_skips_non_object_project_entries_silently(tmp_path, home, bad):
    config = tmp_path / "claude"
    _write(config / ".claude.json", {"projects": {"/a": bad, "/b": _mcp("b")}})

    assert _scan(config, tmp_path / "repo") == ([(".claude.json projects[/b]", _servers("b"))], [])

    _write(config / ".claude.json", {**_mcp("top"), "projects": bad})

    assert _scan(config, tmp_path / "repo") == ([(".claude.json", _servers("top"))], [])


@pytest.mark.parametrize("value", ["./servers.json", ["./a.json"], [], "", 0, False])
def test_mcp_sources_non_object_servers_is_info_under_its_label(tmp_path, home, value):
    config, project = tmp_path / "claude", tmp_path / "repo"
    bad = {"mcpServers": value}
    _write(config / "settings.json", _mcp("g"))
    _write(config / ".claude.json", {"projects": {"/work/a": bad}})
    _write(project / ".mcp.json", bad)
    _install(config, {"alpha@market-a": "2.0.0"})
    _write(_plugin_manifest(config, "alpha@market-a", "2.0.0"), bad)

    found, problems = _scan(config, project)

    assert found == [("global settings.json", _servers("g"))]
    title = "mcpServers is not an inline object; not scanned"
    labels = [".claude.json projects[/work/a]", "project .mcp.json", "plugin:alpha@market-a"]
    assert _problem_fields(problems) == [
        ("INFO", title, "Check the referenced servers by hand", label, None, "config")
        for label in labels
    ]


@pytest.mark.parametrize("content", [b'{"n": ' + b"9" * 5000 + b"}", b"[" * 100_000], ids=["int", "deep"])
def test_mcp_sources_reports_json_the_parser_refuses(tmp_path, home, content):
    config = tmp_path / "claude"
    _write(config / "settings.json", content)

    found, problems = _scan(config, tmp_path / "repo")

    assert found == []
    assert _problem_fields(problems) == [_unparseable(config / "settings.json")]


def test_mcp_sources_requires_a_problems_list(tmp_path, home):
    with pytest.raises(TypeError):
        iter_mcp_sources(tmp_path, tmp_path)


# --- settings env block ---

GHP = "ghp_" + "a1B2c3D4e" * 4
BEARER = "Bearer " + "z9Y8x7W6" * 3


def _env_finding(secret, key, source):
    title = f"hardcoded {find_secret(secret)} in env.{key}"
    fix = "Reference an environment variable instead"
    return ("CRITICAL", title, fix, source, None, "config")


@pytest.mark.parametrize(
    ("key", "secret", "source"),
    [("GH_TOKEN", GHP, "global settings.json"), ("API_AUTH", BEARER, "project .claude/settings.json")],
)
def test_settings_env_secret_is_critical_naming_key_and_file(key, secret, source):
    findings = check_settings_env({"env": {key: secret}}, source)

    assert find_secret(secret) is not None
    assert _problem_fields(findings) == [_env_finding(secret, key, source)]
    assert secret.split()[-1].removeprefix("ghp_") not in repr(findings)


def test_settings_env_reports_every_secret_among_harmless_values():
    env = {"FIRST": GHP, "EDITOR": "vim", "DEBUG": 1, "MIDDLE": BEARER, "LAST": GHP}

    findings = check_settings_env({"env": env}, "local")

    expected = [_env_finding(env[key], key, "local") for key in ("FIRST", "MIDDLE", "LAST")]
    assert sorted(_problem_fields(findings), key=str) == sorted(expected, key=str)


@pytest.mark.parametrize(
    "value",
    ["ghp_", "${GITHUB_TOKEN}", "Bearer ${API_TOKEN}", "", None, 7, True, [GHP], {"nested": GHP}],
)
def test_settings_env_harmless_or_non_string_value_is_not_reported(value):
    assert check_settings_env({"env": {"GH_TOKEN": value}}, "global") == []


@pytest.mark.parametrize(
    "settings",
    [
        {},
        {"env": {}},
        {"env": None},
        {"env": GHP},
        {"env": [GHP]},
        {"env": [["GH_TOKEN", GHP]]},
        {"env": 7},
        {"GH_TOKEN": GHP},
        {"environment": {"GH_TOKEN": GHP}},
        {"mcpServers": {"s": {"env": {"GH_TOKEN": GHP}}}},
    ],
)
def test_settings_env_scans_only_a_top_level_env_object(settings):
    assert check_settings_env(settings, "global") == []
