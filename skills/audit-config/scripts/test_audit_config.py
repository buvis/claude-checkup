"""Integration tests for audit_config.run(): aggregation, ordering, determinism."""

import json

import pytest

import audit_config

UNPARSEABLE = "audit input unparseable; results incomplete"


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Point HOME into the fixture tree so no test reads the real ~/.claude.json."""
    path = tmp_path / "home"
    path.mkdir()
    monkeypatch.setenv("HOME", str(path))
    return path


@pytest.fixture
def config(tmp_path):
    return tmp_path / "claude"


@pytest.fixture
def project(tmp_path):
    return tmp_path / "repo"


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())


def _plugin_manifest(config, key, version):
    name, marketplace = key.split("@")
    cache = config / "plugins" / "cache" / marketplace / name / version
    return cache / ".claude-plugin" / "plugin.json"


def _install(config, versions):
    records = {key: [{"version": version}] for key, version in versions.items()}
    _write(config / "plugins" / "installed_plugins.json", {"version": 2, "plugins": records})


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


def test_run_reports_exposed_bind_from_claude_json_top_level(config, project):
    servers = {"loop": _bind("127.0.0.1"), "wide": _bind("0.0.0.0"), "also": _bind("0.0.0.0")}
    _write(config / ".claude.json", {"mcpServers": servers})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == [
        _bind_hit("also", ".claude.json"),
        _bind_hit("wide", ".claude.json"),
    ]


def test_run_reports_servers_of_every_project_in_claude_json(config, project):
    projects = {
        "/work/a": {"mcpServers": {"first": _npx("-y", "pkg")}},
        "/work/clean": {"mcpServers": {"pinned": _npx("pkg")}},
        "/work/b": {"mcpServers": {"last": _bind("0.0.0.0")}},
    }
    _write(config / ".claude.json", {"projects": projects})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == [
        _npx_hit("first", ".claude.json projects[/work/a]"),
        _bind_hit("last", ".claude.json projects[/work/b]"),
    ]


def test_run_reports_hardcoded_secret_in_project_mcp_json_server_env(config, project, tmp_path):
    servers = {"short": _token("ghp_short"), "leaky": _token("ghp_" + "a" * 36)}
    _write(project / ".mcp.json", {"mcpServers": servers})
    other = tmp_path / "other" / ".mcp.json"
    _write(other, {"mcpServers": {"elsewhere": _token("ghp_" + "c" * 36)}})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == [_token_hit("leaky", "project .mcp.json")]


def test_run_reports_npx_server_defined_only_in_active_plugin_manifest(config, project):
    _install(config, {"alpha@market-a": "2.0.0", "beta@market-b": "3.1.0"})
    for key, version, name in (
        ("alpha@market-a", "2.0.0", "auto"),
        ("alpha@market-a", "1.0.0", "stale"),
        ("beta@market-b", "3.1.0", "other"),
    ):
        manifest = _plugin_manifest(config, key, version)
        _write(manifest, {"mcpServers": {name: _npx("-y", "pkg")}})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == [
        _npx_hit("auto", "plugin:alpha@market-a"),
        _npx_hit("other", "plugin:beta@market-b"),
    ]


def test_run_reports_hardcoded_secrets_in_settings_env(config, project):
    env = {"SHORT": "ghp_short", "GH": "ghp_" + "b" * 36}
    _write(config / "settings.json", {"env": env})
    _write(project / ".claude" / "settings.json", {"env": {"CI_PAT": "ghp_" + "d" * 36}})

    result = audit_config.run(config, project)

    found = _mcp_and_env_findings(result)
    assert [(severity, title) for severity, title, _ in found] == [
        ("CRITICAL", "hardcoded GitHub personal access token in env.CI_PAT"),
        ("CRITICAL", "hardcoded GitHub personal access token in env.GH"),
    ]
    assert found[1][2] == "global settings.json"


def test_run_reports_settings_mcp_server_exactly_once(config, project):
    _write(config / "settings.json", {"mcpServers": {"auto": _npx("-y", "pkg")}})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == [_npx_hit("auto", "global settings.json")]


@pytest.mark.parametrize(
    "relative",
    ["claude/settings.json", "repo/.claude/settings.local.json", "claude/plugins/installed_plugins.json"],
)
def test_run_reports_invalid_utf8_once_and_keeps_scanning(config, project, tmp_path, relative):
    broken = tmp_path / relative
    _write(broken, b'\xff\xfe{"env": {}}')
    _write(project / ".mcp.json", {"mcpServers": {"leaky": _token("ghp_" + "a" * 36)}})

    result = audit_config.run(config, project)

    assert _unparseable(result) == [("HIGH", str(broken))]
    assert _mcp_and_env_findings(result) == [_token_hit("leaky", "project .mcp.json")]


def test_run_reports_plugins_list_in_install_manifest_once(config, project):
    manifest = config / "plugins" / "installed_plugins.json"
    _write(manifest, {"plugins": []})
    _write(config / ".claude.json", {"mcpServers": {"wide": _bind("0.0.0.0")}})

    result = audit_config.run(config, project)

    assert _unparseable(result) == [("HIGH", str(manifest))]
    assert _mcp_and_env_findings(result) == [_bind_hit("wide", ".claude.json")]


def test_run_with_empty_sources_has_no_mcp_findings(config, project):
    _write(config / "settings.json", {"mcpServers": {}, "env": {}})
    _write(config / ".claude.json", {"mcpServers": {}, "projects": {}})
    _write(project / ".mcp.json", {"mcpServers": {}})
    _install(config, {})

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
def test_run_reports_malformed_server_field_and_still_reports_sibling(config, project, field, value):
    servers = {"broken": {"command": "srv", field: value}, "wide": _bind("0.0.0.0")}
    _write(project / ".mcp.json", {"mcpServers": servers})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == sorted([
        _malformed_hit("broken", field, "project .mcp.json"),
        _bind_hit("wide", "project .mcp.json"),
    ])
    [finding] = [f for f in result["findings"] if "malformed" in f["title"]]
    assert "Fix the server definition, then re-run the audit" in finding.values()
    assert "config" in finding.values()


def test_run_checks_the_remaining_fields_of_a_malformed_server(config, project):
    token = "ghp_" + "a" * 36
    servers = {
        "listenv": {**_npx("-y", "pkg"), "env": ["A=1"]},
        "nocmd": {**_token(token), "command": None},
        "intargs": {**_token(token), "args": 5},
    }
    _write(project / ".mcp.json", {"mcpServers": servers})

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


def test_run_names_bad_fields_in_order_for_every_source(config, project):
    all_bad = {"env": "x", "args": 5, "command": None}
    _write(config / "settings.json", {"mcpServers": {"every": all_bad}})
    two_bad = {"env": [], "args": "x", "command": "srv"}
    _write(config / ".claude.json", {"mcpServers": {"pair": two_bad}})
    nulls_are_fine = {"args": None, "env": None}
    _write(project / ".mcp.json", {"mcpServers": {"sparse": nulls_are_fine}})
    _install(config, {"alpha@market-a": "2.0.0"})
    manifest = _plugin_manifest(config, "alpha@market-a", "2.0.0")
    _write(manifest, {"mcpServers": {"shipped": {"command": 7, "env": 7}}})

    result = audit_config.run(config, project)

    assert _mcp_and_env_findings(result) == sorted([
        _malformed_hit("every", "command, args, env", "global settings.json"),
        _malformed_hit("pair", "args, env", ".claude.json"),
        _malformed_hit("shipped", "command, env", "plugin:alpha@market-a"),
    ])


def _install_records(config, plugins):
    """Write raw install records between two good ones that ship an npx -y server."""
    for key in ("first@market-a", "last@market-b"):
        name = key.split("@")[0]
        manifest = _plugin_manifest(config, key, "1.0.0")
        _write(manifest, {"mcpServers": {name: _npx("-y", "pkg")}})
    good = [{"version": "1.0.0"}]
    records = {"first@market-a": good, **plugins, "last@market-b": good}
    path = config / "plugins" / "installed_plugins.json"
    _write(path, {"version": 2, "plugins": records})
    return path


@pytest.mark.parametrize(
    "record",
    ["x", 5, None, ["1.0.0"], {"version": 2}, {"version": 0}, {"version": ["1.0.0"]}],
)
def test_run_reports_bad_install_record_once_and_scans_good_ones(config, project, record):
    expected_hits = [
        _npx_hit("first", "plugin:first@market-a"),
        _npx_hit("last", "plugin:last@market-b"),
    ]
    _install_records(config, {"bare@m": [{}], "nulled@m": [{"version": None}]})
    accepted = audit_config.run(config, project)
    assert _unparseable(accepted) == []
    assert _mcp_and_env_findings(accepted) == expected_hits

    manifest = _install_records(config, {"a@m": [record], "b@m": [record]})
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
    [b'{"n": ' + b"1" * 4301 + b"}", b"[" * 200000],
    ids=["huge-integer", "deep-nesting"],
)
@pytest.mark.parametrize("relative", SETTINGS_FILES)
def test_run_reports_unloadable_settings_once_and_keeps_scanning(
    config, project, tmp_path, relative, payload
):
    broken = tmp_path / relative
    _write(broken, payload)
    good = next(name for name in SETTINGS_FILES if name != relative)
    _write(tmp_path / good, {"env": {"GH": "ghp_" + "b" * 36}})
    _write(project / ".mcp.json", {"mcpServers": {"wide": _bind("0.0.0.0")}})

    result = audit_config.run(config, project)

    assert _unparseable(result) == [("HIGH", str(broken))]
    titles = sorted(title for _, title, _ in _mcp_and_env_findings(result))
    assert titles == [
        _bind_hit("wide", "")[1],
        "hardcoded GitHub personal access token in env.GH",
    ]


def test_run_reports_each_unloadable_settings_file_separately(config, project):
    deep = config / "settings.json"
    huge = project / ".claude" / "settings.local.json"
    _write(deep, b"[" * 200000)
    _write(huge, b"9" * 5000)

    result = audit_config.run(config, project)

    assert sorted(_unparseable(result)) == sorted([("HIGH", str(deep)), ("HIGH", str(huge))])


@pytest.mark.parametrize(
    "payload",
    [b'{"n": ' + b"1" * 4300 + b"}", b'{"n": ' + b"[" * 50 + b"]" * 50 + b"}"],
    ids=["4300-digit-integer", "modest-nesting"],
)
def test_run_accepts_large_but_loadable_settings(config, project, payload):
    for relative in (config / "settings.json", project / ".claude" / "settings.json"):
        _write(relative, payload)

    result = audit_config.run(config, project)

    assert _unparseable(result) == []


NOT_INLINE = "mcpServers is not an inline object; not scanned"
NON_OBJECTS = [[{"a": 1}], [{"b": 2}, {"c": 3}], ["shared"], "shared", 5]


def _run_with_servers(root, filename, global_servers, project_servers):
    """Audit a fresh tree; return (not-inline findings, every other finding)."""
    config, project = root / "claude", root / "repo"
    _write(config / filename, {"mcpServers": global_servers})
    _write(project / ".claude" / filename, {"mcpServers": project_servers})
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
def test_run_treats_one_sided_non_object_mcp_servers_as_empty(tmp_path, filename, bad, bad_side):
    good = {"shared": {"command": "srv"}, "other": {"command": "srv"}}
    pair = (bad, good) if bad_side == "global" else (good, bad)
    empty_pair = ({}, good) if bad_side == "global" else (good, {})

    hits, others = _run_with_servers(tmp_path / "bad", filename, *pair)
    _, baseline = _run_with_servers(tmp_path / "empty", filename, *empty_pair)

    assert [severity for severity, _ in hits] == ["INFO"]
    if bad_side == "global":
        assert hits[0][1] == f"global {filename}"
    else:
        assert hits[0][1] != f"global {filename}"
    assert others == baseline


@pytest.mark.parametrize("bad", NON_OBJECTS)
def test_run_reports_non_object_mcp_servers_in_each_bad_file(tmp_path, bad):
    global_only, _ = _run_with_servers(tmp_path / "g", "settings.json", bad, {})
    project_only, _ = _run_with_servers(tmp_path / "p", "settings.json", {}, bad)

    hits, others = _run_with_servers(tmp_path / "both", "settings.json", bad, bad)
    _, baseline = _run_with_servers(tmp_path / "empty", "settings.json", {}, {})

    assert len(global_only) == len(project_only) == 1
    assert global_only != project_only
    assert sorted(hits) == sorted(global_only + project_only)
    assert others == baseline


def test_run_still_compares_object_mcp_servers_across_levels(tmp_path):
    shared = {"shared": {"command": "srv"}}

    hits, both = _run_with_servers(tmp_path / "both", "settings.json", shared, shared)
    _, one = _run_with_servers(tmp_path / "one", "settings.json", shared, {})

    assert hits == []
    assert len(both) > len(one)
