"""Integration tests for audit_config.run(): aggregation, ordering, determinism."""

import itertools
import json
import sys

import pytest

import audit_config
import checks_permissions

UNPARSEABLE = "audit input unparseable; results incomplete"

pytestmark = pytest.mark.usefixtures("home")


@pytest.fixture
def config(tmp_path):
    return tmp_path / "claude"


@pytest.fixture
def project(tmp_path):
    return tmp_path / "repo"


def _npx(*args):
    return {"command": "npx", "args": list(args)}


def _bind(host):
    return {"command": "srv", "args": ["--host", host]}


def _token(value):
    return {"command": "srv", "env": {"TOKEN": value}}


def _npx_hit(name, source):
    title = f"MCP server '{name}' uses npx -y (auto-installs unreviewed)"
    return ("HIGH", title, source)


def _bind_hit(name, source):
    title = f"MCP server '{name}' binds to 0.0.0.0 (network-exposed)"
    return ("HIGH", title, source)


def _token_hit(name, source):
    title = f"MCP server '{name}' has a hardcoded GitHub personal access token in env.TOKEN"
    return ("CRITICAL", title, source)


def _mcp_and_env_findings(result):
    """Every MCP server or settings env finding, duplicates kept."""
    return sorted(
        (f["severity"], f["title"], f["file"])
        for f in result["findings"]
        if f["title"].startswith("MCP server") or " in env." in f["title"]
    )


def _unparseable(result):
    return [(f["severity"], f["file"]) for f in result["findings"] if f["title"] == UNPARSEABLE]


def test_run_reports_exposed_bind_from_claude_json_top_level(config, project, write):
    servers = {"loop": _bind("127.0.0.1"), "wide": _bind("0.0.0.0"), "also": _bind("0.0.0.0")}
    write(config / ".claude.json", {"mcpServers": servers})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == [
        _bind_hit("also", ".claude.json"),
        _bind_hit("wide", ".claude.json"),
    ]


def test_run_reports_servers_of_every_project_in_claude_json(config, project, write):
    projects = {
        "/work/a": {"mcpServers": {"first": _npx("-y", "pkg")}},
        "/work/clean": {"mcpServers": {"pinned": _npx("pkg")}},
        "/work/b": {"mcpServers": {"last": _bind("0.0.0.0")}},
    }
    write(config / ".claude.json", {"projects": projects})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == [
        _npx_hit("first", ".claude.json projects[/work/a]"),
        _bind_hit("last", ".claude.json projects[/work/b]"),
    ]


def test_run_reports_hardcoded_secret_in_project_mcp_json_server_env(config, project, tmp_path, write):
    servers = {"short": _token("ghp_short"), "leaky": _token("ghp_" + "a" * 36)}
    write(project / ".mcp.json", {"mcpServers": servers})
    other = tmp_path / "other" / ".mcp.json"
    write(other, {"mcpServers": {"elsewhere": _token("ghp_" + "c" * 36)}})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == [_token_hit("leaky", "project .mcp.json")]


def test_run_reports_npx_server_defined_only_in_active_plugin_manifest(config, project, write, plugin_manifest, install):
    install(config, {"alpha@market-a": "2.0.0", "beta@market-b": "3.1.0"})
    for key, version, name in (
        ("alpha@market-a", "2.0.0", "auto"),
        ("alpha@market-a", "1.0.0", "stale"),
        ("beta@market-b", "3.1.0", "other"),
    ):
        manifest = plugin_manifest(config, key, version)
        write(manifest, {"mcpServers": {name: _npx("-y", "pkg")}})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == [
        _npx_hit("auto", "plugin:alpha@market-a"),
        _npx_hit("other", "plugin:beta@market-b"),
    ]


def test_run_reports_hardcoded_secrets_in_settings_env(config, project, write):
    env = {"SHORT": "ghp_short", "GH": "ghp_" + "b" * 36}
    write(config / "settings.json", {"env": env})
    write(project / ".claude" / "settings.json", {"env": {"CI_PAT": "ghp_" + "d" * 36}})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == [
        ("CRITICAL", "hardcoded GitHub personal access token in env.CI_PAT", "project .claude/settings.json"),
        ("CRITICAL", "hardcoded GitHub personal access token in env.GH", "global settings.json"),
    ]


def test_run_reports_settings_mcp_server_exactly_once(config, project, write):
    write(config / "settings.json", {"mcpServers": {"auto": _npx("-y", "pkg")}})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == [_npx_hit("auto", "global settings.json")]


@pytest.mark.parametrize(
    "relative",
    ["claude/settings.json", "repo/.claude/settings.local.json", "claude/plugins/installed_plugins.json"],
)
def test_run_reports_invalid_utf8_once_and_keeps_scanning(config, project, tmp_path, relative, write):
    broken = tmp_path / relative
    write(broken, b'\xff\xfe{"env": {}}')
    write(project / ".mcp.json", {"mcpServers": {"leaky": _token("ghp_" + "a" * 36)}})

    result = audit_config.run(config, project)

    assert _unparseable(result) == [("HIGH", str(broken))]
    assert _mcp_and_env_findings(result) == [_token_hit("leaky", "project .mcp.json")]


def test_run_reports_plugins_list_in_install_manifest_once(config, project, write):
    manifest = config / "plugins" / "installed_plugins.json"
    write(manifest, {"plugins": []})
    write(config / ".claude.json", {"mcpServers": {"wide": _bind("0.0.0.0")}})

    result = audit_config.run(config, project)

    assert _unparseable(result) == [("HIGH", str(manifest))]
    assert _mcp_and_env_findings(result) == [_bind_hit("wide", ".claude.json")]


def test_run_with_empty_sources_has_no_mcp_findings(config, project, write, install):
    write(config / "settings.json", {"mcpServers": {}, "env": {}})
    write(config / ".claude.json", {"mcpServers": {}, "projects": {}})
    write(project / ".mcp.json", {"mcpServers": {}})
    install(config, {})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == []
    assert _unparseable(result) == []


def test_run_aggregates_sorts_and_is_deterministic(tmp_path):
    config = tmp_path / "claude"
    config.mkdir()
    (config / "settings.json").write_text(json.dumps({"permissions": {"allow": ["Bash(*)"]}}))
    project = tmp_path / "repo"
    (project / ".claude").mkdir(parents=True)
    (project / ".claude" / "settings.json").write_text(json.dumps({"typo_key": 1}))

    result = audit_config.run(config, project)

    assert result["audit"] == "config"
    order = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"]
    sevs = [f["severity"] for f in result["findings"]]
    assert sevs == sorted(sevs, key=order.index)  # most urgent first
    assert result["summary"]["CRITICAL"] >= 1
    assert any("usage telemetry absent" in f["title"] for f in result["findings"])
    assert audit_config.run(config, project) == result  # same input -> same output


def test_run_with_nothing_to_scan_is_empty(tmp_path):
    result = audit_config.run(tmp_path / "absent", tmp_path / "absent")
    assert result["findings"] == []
    assert result["summary"]["CRITICAL"] == 0


def _malformed_hit(name, fields, source):
    title = f"MCP server '{name}' has malformed {fields}; results incomplete"
    return ("HIGH", title, source)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("command", None),
        ("command", 5),
        ("command", ["npx"]),
        ("args", 5),
        ("args", 0),
        ("args", "--host"),
        ("args", {}),
        ("env", ["A=1"]),
        ("env", []),
        ("env", "A=1"),
    ],
)
def test_run_reports_malformed_server_field_and_still_reports_sibling(config, project, field, value, write):
    servers = {"broken": {"command": "srv", field: value}, "wide": _bind("0.0.0.0")}
    write(project / ".mcp.json", {"mcpServers": servers})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == sorted([
        _malformed_hit("broken", field, "project .mcp.json"),
        _bind_hit("wide", "project .mcp.json"),
    ])
    [finding] = [f for f in result["findings"] if "malformed" in f["title"]]
    assert "Fix the server definition, then re-run the audit" in finding.values()
    assert "config" in finding.values()


def test_run_checks_the_remaining_fields_of_a_malformed_server(config, project, write):
    token = "ghp_" + "a" * 36
    servers = {
        "listenv": {**_npx("-y", "pkg"), "env": ["A=1"]},
        "nocmd": {**_token(token), "command": None},
        "intargs": {**_token(token), "args": 5},
    }
    write(project / ".mcp.json", {"mcpServers": servers})

    result = audit_config.run(config, project)

    source = "project .mcp.json"
    assert _mcp_and_env_findings(result) == sorted([
        _malformed_hit("listenv", "env", source),
        _npx_hit("listenv", source),
        _malformed_hit("nocmd", "command", source),
        _token_hit("nocmd", source),
        _malformed_hit("intargs", "args", source),
        _token_hit("intargs", source),
    ])


def test_run_names_bad_fields_in_order_for_every_source(config, project, write, plugin_manifest, install):
    all_bad = {"env": "x", "args": 5, "command": None}
    write(config / "settings.json", {"mcpServers": {"every": all_bad}})
    two_bad = {"env": [], "args": "x", "command": "srv"}
    write(config / ".claude.json", {"mcpServers": {"pair": two_bad}})
    nulls_are_fine = {"args": None, "env": None}
    write(project / ".mcp.json", {"mcpServers": {"sparse": nulls_are_fine}})
    install(config, {"alpha@market-a": "2.0.0"})
    manifest = plugin_manifest(config, "alpha@market-a", "2.0.0")
    write(manifest, {"mcpServers": {"shipped": {"command": 7, "env": 7}}})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == sorted([
        _malformed_hit("every", "command, args, env", "global settings.json"),
        _malformed_hit("pair", "args, env", ".claude.json"),
        _malformed_hit("shipped", "command, env", "plugin:alpha@market-a"),
    ])


def test_run_reports_non_object_server_entry_and_keeps_siblings(config, project, write):
    servers = {"stringly": "npx -y pkg", "auto": _npx("-y", "pkg")}
    write(project / ".mcp.json", {"mcpServers": servers})

    result = audit_config.run(config, project)

    title = "MCP server 'stringly' is not an object; results incomplete"
    assert _mcp_and_env_findings(result) == sorted([
        ("HIGH", title, "project .mcp.json"),
        _npx_hit("auto", "project .mcp.json"),
    ])
    [finding] = [f for f in result["findings"] if f["title"] == title]
    assert "Fix the server definition, then re-run the audit" in finding.values()
    assert "config" in finding.values()


def _install_records(write, plugin_manifest, config, plugins):
    """Write raw install records between two good ones that ship an npx -y server."""
    for key in ("first@market-a", "last@market-b"):
        name = key.split("@")[0]
        manifest = plugin_manifest(config, key, "1.0.0")
        write(manifest, {"mcpServers": {name: _npx("-y", "pkg")}})
    good = [{"version": "1.0.0"}]
    records = {"first@market-a": good, **plugins, "last@market-b": good}
    path = config / "plugins" / "installed_plugins.json"
    write(path, {"version": 2, "plugins": records})
    return path


@pytest.mark.parametrize(
    "record",
    ["x", 5, None, ["1.0.0"], {"version": 2}, {"version": 0}, {"version": ["1.0.0"]}],
)
def test_run_reports_bad_install_record_once_and_scans_good_ones(config, project, record, write, plugin_manifest):
    expected_hits = [
        _npx_hit("first", "plugin:first@market-a"),
        _npx_hit("last", "plugin:last@market-b"),
    ]
    _install_records(write, plugin_manifest, config, {"bare@m": [{}], "nulled@m": [{"version": None}]})
    accepted = audit_config.run(config, project)
    assert _unparseable(accepted) == []
    assert _mcp_and_env_findings(accepted) == expected_hits

    manifest = _install_records(write, plugin_manifest, config, {"a@m": [record], "b@m": [record]})
    result = audit_config.run(config, project)

    assert _unparseable(result) == [("HIGH", str(manifest))]
    assert _mcp_and_env_findings(result) == expected_hits


SETTINGS_FILES = [
    "claude/settings.json",
    "claude/settings.local.json",
    "repo/.claude/settings.json",
    "repo/.claude/settings.local.json",
]


@pytest.mark.parametrize(
    "payload",
    # Only an interpreter with the integer-string limit refuses the huge integer.
    (
        [pytest.param(b'{"n": ' + b"1" * 4301 + b"}", id="huge-integer")]
        if hasattr(sys, "get_int_max_str_digits")
        else []
    )
    + [pytest.param(b"[" * 200000, id="deep-nesting")],
)
@pytest.mark.parametrize("relative", SETTINGS_FILES)
def test_run_reports_unloadable_settings_once_and_keeps_scanning(config, project, tmp_path, relative, payload, write):
    broken = tmp_path / relative
    write(broken, payload)
    good = next(name for name in SETTINGS_FILES if name != relative)
    write(tmp_path / good, {"env": {"GH": "ghp_" + "b" * 36}})
    write(project / ".mcp.json", {"mcpServers": {"wide": _bind("0.0.0.0")}})

    result = audit_config.run(config, project)

    assert _unparseable(result) == [("HIGH", str(broken))]
    titles = sorted(title for _, title, _ in _mcp_and_env_findings(result))
    assert titles == [
        _bind_hit("wide", "")[1],
        "hardcoded GitHub personal access token in env.GH",
    ]


def test_run_reports_each_unloadable_settings_file_separately(config, project, write):
    deep = config / "settings.json"
    huge = project / ".claude" / "settings.local.json"
    write(deep, b"[" * 200000)
    write(huge, b"9" * 5000)

    result = audit_config.run(config, project)

    assert sorted(_unparseable(result)) == sorted([("HIGH", str(deep)), ("HIGH", str(huge))])


@pytest.mark.parametrize(
    "payload",
    [b'{"n": ' + b"1" * 4300 + b"}", b'{"n": ' + b"[" * 50 + b"]" * 50 + b"}"],
    ids=["4300-digit-integer", "modest-nesting"],
)
def test_run_accepts_large_but_loadable_settings(config, project, payload, write):
    for relative in (config / "settings.json", project / ".claude" / "settings.json"):
        write(relative, payload)

    result = audit_config.run(config, project)

    assert _unparseable(result) == []


NOT_INLINE = "mcpServers is not an inline object; not scanned"
NON_OBJECTS = [[{"a": 1}], [{"b": 2}, {"c": 3}], ["shared"], "shared", 5]


def _run_with_servers(write, root, filename, global_servers, project_servers):
    """Audit a fresh tree; return (not-inline findings, every other finding)."""
    config, project = root / "claude", root / "repo"
    write(config / filename, {"mcpServers": global_servers})
    write(project / ".claude" / filename, {"mcpServers": project_servers})
    findings = audit_config.run(config, project)["findings"]
    hits = [(f["severity"], f["file"]) for f in findings if f["title"] == NOT_INLINE]
    others = sorted(
        (f["severity"], f["title"], f["file"]) for f in findings if f["title"] != NOT_INLINE
    )
    # Paths differ between trees; strip the root so two runs compare equal.
    return hits, [tuple(str(part).replace(str(root), "") for part in f) for f in others]


@pytest.mark.parametrize("filename", ["settings.json", "settings.local.json"])
@pytest.mark.parametrize("bad", NON_OBJECTS)
@pytest.mark.parametrize("bad_side", ["global", "project"])
def test_run_treats_one_sided_non_object_mcp_servers_as_empty(tmp_path, filename, bad, bad_side, write):
    good = {"shared": {"command": "srv"}, "other": {"command": "srv"}}
    pair = (bad, good) if bad_side == "global" else (good, bad)
    empty_pair = ({}, good) if bad_side == "global" else (good, {})

    hits, others = _run_with_servers(write, tmp_path / "bad", filename, *pair)
    _, baseline = _run_with_servers(write, tmp_path / "empty", filename, *empty_pair)

    assert [severity for severity, _ in hits] == ["INFO"]
    if bad_side == "global":
        assert hits[0][1] == f"global {filename}"
    else:
        assert hits[0][1] == f"project .claude/{filename}"
    assert others == baseline


@pytest.mark.parametrize("bad", NON_OBJECTS)
def test_run_reports_non_object_mcp_servers_in_each_bad_file(tmp_path, bad, write):
    global_only, _ = _run_with_servers(write, tmp_path / "g", "settings.json", bad, {})
    project_only, _ = _run_with_servers(write, tmp_path / "p", "settings.json", {}, bad)

    hits, others = _run_with_servers(write, tmp_path / "both", "settings.json", bad, bad)
    _, baseline = _run_with_servers(write, tmp_path / "empty", "settings.json", {}, {})

    assert len(global_only) == len(project_only) == 1
    assert global_only != project_only
    assert sorted(hits) == sorted(global_only + project_only)
    assert others == baseline


def _duplicate_of_global(findings):
    return [
        title
        for severity, title, _ in findings
        if severity == "LOW"
        and title.startswith("MCP server 'shared' in")
        and title.endswith("duplicates global")
    ]


def test_run_still_compares_object_mcp_servers_across_levels(tmp_path, write):
    shared = {"shared": {"command": "srv"}}

    hits, both = _run_with_servers(write, tmp_path / "both", "settings.json", shared, shared)
    _, one = _run_with_servers(write, tmp_path / "one", "settings.json", shared, {})

    assert hits == []
    assert len(_duplicate_of_global(both)) == 1
    assert _duplicate_of_global(one) == []


NO_DENY = "allow list present but no deny list defined"
SOURCES = {
    "claude/settings.json": "global settings.json",
    "claude/settings.local.json": "global settings.local.json",
    "repo/.claude/settings.json": "project .claude/settings.json",
    "repo/.claude/settings.local.json": "project .claude/settings.local.json",
}


def _hits(result):
    return [(f["severity"], f["title"], f["file"]) for f in result["findings"]]


def _no_deny(result):
    return sorted((f["severity"], f["file"]) for f in result["findings"] if f["title"] == NO_DENY)


def _critical(result):
    """Files of every CRITICAL except the separate project-versus-global deny check."""
    return [
        f["file"]
        for f in result["findings"]
        if f["severity"] == "CRITICAL" and not f["title"].endswith(", which global denies")
    ]


def test_run_accepts_project_local_allow_list_when_global_settings_deny(config, project, write):
    write(project / ".claude" / "settings.local.json", {"permissions": {"allow": ["Bash(ls:*)"]}})
    write(config / "settings.json", {"permissions": {"deny": ["Bash(sudo:*)", "Read(.env)"]}})

    assert _no_deny(audit_config.run(config, project)) == []


@pytest.mark.parametrize("denying", SETTINGS_FILES)
def test_run_lets_a_deny_list_in_any_file_cover_every_other_file(config, project, tmp_path, denying, write):
    allowing = [name for name in SETTINGS_FILES if name != denying]
    for name in allowing:
        write(tmp_path / name, {"permissions": {"allow": ["Bash(*)", "Bash(pwd)"]}})
    # An empty deny list keeps the cross-level override findings equal in both runs.
    write(tmp_path / denying, {"permissions": {"deny": []}})
    before = audit_config.run(config, project)
    assert _no_deny(before) == sorted(("MEDIUM", SOURCES[name]) for name in allowing)
    kept = [hit for hit in _hits(before) if hit[1] != NO_DENY]
    assert {SOURCES[name] for name in allowing} <= {source for _, _, source in kept}

    write(tmp_path / denying, {"permissions": {"deny": ["Read(.env)"]}})
    after = audit_config.run(config, project)

    assert [hit for hit in _hits(after) if hit[1] != NO_DENY] == kept
    assert _no_deny(after) == []


@pytest.mark.parametrize("denying", SETTINGS_FILES)
def test_run_counts_a_deny_list_whose_file_also_has_an_allow_list(config, project, tmp_path, denying, write):
    for name in SETTINGS_FILES:
        write(tmp_path / name, {"permissions": {"allow": ["Bash(ls:*)"]}})
    assert len(_no_deny(audit_config.run(config, project))) == len(SETTINGS_FILES)

    write(tmp_path / denying, {"permissions": {"allow": ["Bash(ls:*)"], "deny": ["Read(.env)"]}})

    assert _no_deny(audit_config.run(config, project)) == []


@pytest.mark.parametrize("denying", list(itertools.combinations(SETTINGS_FILES, 2)))
def test_run_covers_allow_lists_when_two_files_deny(config, project, tmp_path, denying, write):
    allowing = [name for name in SETTINGS_FILES if name not in denying]
    for name in allowing:
        write(tmp_path / name, {"permissions": {"allow": ["Bash(ls:*)"]}})
    assert _no_deny(audit_config.run(config, project)) == sorted(("MEDIUM", SOURCES[name]) for name in allowing)

    for name, entry in zip(denying, ("Read(.env)", "Bash(sudo:*)")):
        write(tmp_path / name, {"permissions": {"deny": [entry]}})

    assert _no_deny(audit_config.run(config, project)) == []


@pytest.mark.parametrize("permissions", [{}, {"deny": []}, {"ask": ["Bash(sudo:*)"]}])
def test_run_reports_every_allow_list_when_no_file_denies(
    config, project, tmp_path, permissions, write, monkeypatch
):
    allowing = [name for name in SETTINGS_FILES if name != "repo/.claude/settings.json"]
    for name in allowing:
        write(tmp_path / name, {"permissions": {"allow": ["Bash(ls:*)"], **permissions}})
    write(project / ".claude" / "settings.json", {"permissions": {"allow": [], **permissions}})
    # A deny list outside the audited project must not count, even from the cwd.
    write(tmp_path / "other" / ".claude" / "settings.json", {"permissions": {"deny": ["Bash(sudo:*)"]}})
    monkeypatch.chdir(tmp_path / "other")

    result = audit_config.run(config, project)

    assert _no_deny(result) == sorted(("MEDIUM", SOURCES[name]) for name in allowing)


def test_run_does_not_count_a_deny_list_in_an_unparseable_file(config, project, write):
    broken = config / "settings.json"
    write(broken, b'{"permissions": {"deny": ["Bash(sudo:*)"]}')
    write(project / ".claude" / "settings.json", {"permissions": {"allow": ["Bash(ls:*)"]}})

    result = audit_config.run(config, project)

    assert _unparseable(result) == [("HIGH", str(broken))]
    assert _no_deny(result) == [("MEDIUM", "project .claude/settings.json")]


@pytest.mark.parametrize("conflicted", SETTINGS_FILES)
def test_run_still_reports_a_deny_conflict_within_one_file(config, project, tmp_path, conflicted, write):
    # Every other file denies what this one allows; that is not a conflict.
    for other in SETTINGS_FILES:
        if other != conflicted:
            write(tmp_path / other, {"permissions": {"deny": ["Bash(git status:*)"]}})
    allow = ["Bash(ls:*)", "Bash(git status:*)"]
    for own_deny in ({}, {"deny": ["Bash(git stash:*)"]}):
        write(tmp_path / conflicted, {"permissions": {"allow": allow, **own_deny}})
        assert _critical(audit_config.run(config, project)) == []

    write(tmp_path / conflicted, {"permissions": {"allow": allow, "deny": ["Bash(git status:*)"]}})
    result = audit_config.run(config, project)

    assert _critical(result) == [SOURCES[conflicted]]
    assert _no_deny(result) == []


def _check_permissions(permissions, *args):
    settings = {"permissions": permissions}
    findings = checks_permissions.check_permissions(settings, "some.json", json.dumps(settings), *args)
    return [(f.severity, f.title) for f in findings]


def test_check_permissions_drops_only_the_no_deny_finding_when_deny_is_elsewhere():
    unprotected = {"allow": ["Bash(*)", "Bash(ls:*)"]}
    default = _check_permissions(unprotected)
    assert ("MEDIUM", NO_DENY) in default
    assert _check_permissions(unprotected, False) == default
    assert _check_permissions(unprotected, True) == [f for f in default if f != ("MEDIUM", NO_DENY)]

    conflict = {"allow": ["Bash(git status:*)"], "deny": ["Bash(git status:*)"]}
    assert "CRITICAL" in [severity for severity, _ in _check_permissions(conflict)]
    assert _check_permissions(conflict, True) == _check_permissions(conflict)
