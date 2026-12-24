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
        _bind_hit("last", ".claude.json projects[/work/b]"),
        _npx_hit("first", ".claude.json projects[/work/a]"),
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
