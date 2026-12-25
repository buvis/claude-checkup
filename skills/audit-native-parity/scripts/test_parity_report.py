"""Tests for parity_report detection: register, version, schema, live components."""

from __future__ import annotations

import http.client
import http.server
import io
import json
import os
import subprocess
import threading
import time
import urllib.error
from pathlib import Path

import parity_report
import pytest

SHIPPED_REGISTER = (
    Path(__file__).resolve().parents[1] / "references" / "parity-register.json")
SEED = [
    {"component": "notify.py", "twin": "agentPushNotifEnabled setting",
     "verdict": "partial", "setting": "agentPushNotifEnabled", "min_version": "2.1.119"},
    {"component": "review-fanout.workflow.js", "twin": "native Workflow tool",
     "verdict": "partial", "setting": "disableWorkflows"},
    {"component": "track_cost.py", "twin": "native telemetry",
     "verdict": "partial", "env": "CLAUDE_CODE_ENABLE_TELEMETRY"},
    {"component": "autoclaude loop", "twin": "native cron/scheduled agents",
     "verdict": "partial", "env": "CLAUDE_CODE_DISABLE_CRON"},
    {"component": "warden ask surface", "twin": "autoMode classifier",
     "verdict": "partial", "setting": "autoMode"},
]
URL = "https://www.schemastore.org/claude-code-settings.json"
MAX_BYTES = 2_000_000
BAD_FILES = {
    "invalid-json": b'{"properties": ',
    "not-utf8": b'{"properties": {}, "x": "\xff"}',
    "too-deep": b"[" * 100_000,
}


def _entry(**changes) -> dict:
    return {"component": "a.py", "twin": "A", "verdict": "full", "setting": "a", **changes}


def _without(key: str) -> dict:
    return {name: value for name, value in _entry().items() if name != key}


# --- version ---------------------------------------------------------------


@pytest.mark.parametrize("text, expected", [
    ("2.1.357 (Claude Code)", (2, 1, 357)),
    ("claude v10.0.3, node 22.4.1", (10, 0, 3)),
])
def test_parses_the_first_three_part_version(text, expected):
    assert parity_report.parse_version(text) == expected


@pytest.mark.parametrize("text", ["", "2.1 (Claude Code)", "2.x.357"])
def test_rejects_text_without_a_three_part_version(text):
    with pytest.raises(ValueError):
        parity_report.parse_version(text)


@pytest.mark.parametrize("stdout, expected", [
    ("2.1.357 (Claude Code)\n", (2, 1, 357)),
    ("3.0.12 (Claude Code)\n", (3, 0, 12)),
])
def test_reads_the_version_from_the_claude_cli(fake_claude, stdout, expected):
    calls = fake_claude(stdout)

    assert parity_report.claude_version() == expected
    assert calls == [(["claude", "--version"], {
        "capture_output": True, "text": True, "timeout": 30, "check": True})]


@pytest.mark.parametrize("error", [
    subprocess.CalledProcessError(1, ["claude", "--version"], "", "boom"),
    FileNotFoundError(2, "No such file or directory", "claude"),
])
def test_surfaces_a_failed_claude_version_call(fake_claude, error):
    fake_claude(error=error)

    with pytest.raises(type(error)):
        parity_report.claude_version()


# --- register --------------------------------------------------------------


def test_shipped_register_holds_exactly_the_five_seed_entries():
    assert json.loads(SHIPPED_REGISTER.read_text(encoding="utf-8")) == SEED
    assert parity_report.load_register(SHIPPED_REGISTER) == SEED


@pytest.mark.parametrize("entries", [
    [],
    [_entry(), _entry(component="b.py", verdict="partial")],
    [{"component": "no-twin.py", "twin": None, "verdict": "none"}],
    [{"component": "env.py", "twin": "E", "verdict": "partial", "env": "E_VAR"},
     {"component": "ver.py", "twin": "V", "verdict": "full", "min_version": "2.10.0"}],
], ids=["empty", "two-entries", "none-without-probe", "single-env-or-version-probe"])
def test_loads_a_valid_register_unchanged(tmp_path, write_json, entries):
    path = write_json(tmp_path / "register.json", entries)

    assert parity_report.load_register(path) == entries


BAD_REGISTERS = {
    "object-root": {"entries": [_entry()]},
    "string-entry": [_entry(), "b.py"],
    "no-component": [_without("component")],
    "no-twin-key": [_without("twin")],
    "no-verdict": [_without("verdict")],
    "none-verdict-without-twin-key": [{"component": "a.py", "verdict": "none"}],
    "component-not-a-string": [_entry(component=7)],
    "empty-component": [_entry(component="")],
    "near-miss-verdict": [_entry(verdict="fully")],
    "uppercase-verdict": [_entry(verdict="FULL")],
    "list-verdict": [_entry(verdict=["full"])],
    "full-with-null-twin": [_entry(twin=None)],
    "partial-with-empty-twin": [_entry(verdict="partial", twin="")],
    "twin-is-a-number": [_entry(twin=7)],
    "twin-is-a-list": [_entry(twin=["a"])],
    "none-verdict-with-a-numeric-twin": [
        {"component": "a.py", "twin": 7, "verdict": "none"}],
    "full-without-probe": [_without("setting")],
    "partial-without-probe": [{**_without("setting"), "verdict": "partial"}],
    "setting-not-a-string": [_entry(setting=5)],
    "env-not-a-string": [_entry(env=["E_VAR"])],
    "empty-setting-as-only-probe": [_entry(setting="")],
    "empty-env-as-only-probe": [{**_without("setting"), "env": ""}],
    "empty-env-beside-a-setting": [_entry(env="")],
    "two-part-min-version": [_entry(min_version="2.1")],
    "four-part-min-version": [_entry(min_version="2.1.119.4")],
    "min-version-not-a-string": [_entry(min_version=2)],
    "misspelled-min-version": [_entry(min_versoin="2.1.119")],
    "duplicate-component": [_entry(), _entry(component="b.py"), _entry(twin="Other")],
}


@pytest.mark.parametrize("data", BAD_REGISTERS.values(), ids=BAD_REGISTERS.keys())
def test_rejects_a_malformed_register_and_names_the_file(tmp_path, write_json, data):
    path = write_json(tmp_path / "register.json", data)

    with pytest.raises(ValueError) as caught:
        parity_report.load_register(path)

    assert str(path) in str(caught.value)


@pytest.mark.parametrize("content", BAD_FILES.values(), ids=BAD_FILES.keys())
@pytest.mark.parametrize("loader", ["load_register", "load_schema"])
def test_unparseable_file_is_a_value_error_naming_the_file(tmp_path, loader, content):
    path = tmp_path / "broken.json"
    path.write_bytes(content)

    with pytest.raises(ValueError) as caught:
        getattr(parity_report, loader)(path)

    assert str(caught.value).startswith(f"{path}: ")


# --- schema ----------------------------------------------------------------


class _Body(io.BytesIO):
    """An HTTP response body that records the size of every read."""

    def __init__(self, content: bytes, error=None) -> None:
        super().__init__(content)
        self.sizes = []
        self.error = error

    def read(self, size=-1):
        self.sizes.append(size)
        if self.error is not None:
            raise self.error
        return super().read(size)


def _patch_open(monkeypatch, action) -> list:
    """Replace the opener; action() supplies the response. Returns the calls."""
    calls = []

    def fake_open(url, data=None, timeout=None):
        calls.append((url, timeout, threading.current_thread()))
        return action()

    monkeypatch.setattr(parity_report._OPENER, "open", fake_open)
    return calls


def _padded_schema(size: int) -> bytes:
    return b'{"properties": {"a": {}}}'.ljust(size)


def _fail(error):
    raise error


@pytest.mark.parametrize("schema", [
    {"properties": {"autoMode": {"type": "object"}}},
    {"$id": "x", "properties": {}},
])
def test_loads_the_schema_from_a_file_without_fetching(
        tmp_path, monkeypatch, write_json, schema):
    calls = _patch_open(monkeypatch, lambda: _Body(b'{"properties": {"net": {}}}'))
    path = write_json(tmp_path / "schema.json", schema)

    assert parity_report.load_schema(path) == schema
    assert calls == []


@pytest.mark.parametrize("schema", [[], {}, {"properties": ["autoMode"]}, {"property": {}}])
@pytest.mark.parametrize("fetched", [True, False])
def test_rejects_a_schema_without_an_object_of_properties(
        tmp_path, monkeypatch, write_json, schema, fetched):
    path = write_json(tmp_path / "schema.json", schema)
    _patch_open(monkeypatch, lambda: _Body(json.dumps(schema).encode()))

    with pytest.raises(ValueError) as caught:
        parity_report.load_schema(None if fetched else path)

    assert (URL if fetched else str(path)) in str(caught.value)


@pytest.mark.parametrize("schema", [
    {"properties": {"autoMode": {}}},
    {"properties": {"env": {"properties": {"E_VAR": {}}}}},
])
def test_fetches_the_schema_once_in_a_daemon_thread(monkeypatch, schema):
    body = _Body(json.dumps(schema).encode())
    calls = _patch_open(monkeypatch, lambda: body)

    assert parity_report.load_schema(None) == schema

    [(url, timeout, thread)] = calls
    assert (url, timeout) == (URL, 20)
    assert thread is not threading.current_thread()
    assert thread.daemon
    assert body.sizes == [MAX_BYTES + 1]
    assert parity_report.SCHEMA_DEADLINE_S == 30


@pytest.mark.parametrize("fetched", [True, False])
def test_accepts_a_schema_of_the_maximum_size_and_rejects_one_byte_more(
        tmp_path, monkeypatch, fetched):
    path = tmp_path / "schema.json"

    def load(size: int) -> dict:
        path.write_bytes(_padded_schema(size))
        _patch_open(monkeypatch, lambda: _Body(_padded_schema(size)))
        return parity_report.load_schema(None if fetched else path)

    assert load(MAX_BYTES) == {"properties": {"a": {}}}
    with pytest.raises(ValueError) as caught:
        load(MAX_BYTES + 1)
    assert (URL if fetched else str(path)) in str(caught.value)


@pytest.mark.parametrize("action, expected", [
    (lambda: _fail(urllib.error.URLError("no route")), (OSError, ValueError)),
    (lambda: _fail(TimeoutError("timed out")), (OSError, ValueError)),
    (lambda: _fail(http.client.BadStatusLine("junk")), ValueError),
    (lambda: _Body(b"", http.client.IncompleteRead(b'{"properties": {}}')), ValueError),
    (lambda: _Body(BAD_FILES["invalid-json"]), ValueError),
    (lambda: _Body(BAD_FILES["not-utf8"]), ValueError),
    (lambda: _Body(BAD_FILES["too-deep"]), ValueError),
], ids=["url-error", "timeout", "bad-status", "incomplete-read",
        "invalid-json", "not-utf8", "too-deep"])
def test_failed_fetch_raises_an_error_naming_the_url(monkeypatch, action, expected):
    _patch_open(monkeypatch, action)

    with pytest.raises(expected) as caught:
        parity_report.load_schema(None)

    assert URL in str(caught.value)


@pytest.mark.parametrize("blocks_in", ["open", "read"])
def test_fetch_past_the_deadline_raises_instead_of_waiting(monkeypatch, blocks_in):
    release = threading.Event()

    class SlowBody(_Body):
        def read(self, size=-1):
            release.wait(20)
            return super().read(size)

    def action():
        if blocks_in == "open":
            release.wait(20)
            return _Body(_padded_schema(100))
        return SlowBody(_padded_schema(100))

    _patch_open(monkeypatch, action)
    monkeypatch.setattr(parity_report, "SCHEMA_DEADLINE_S", 0.1)
    started = time.monotonic()
    try:
        with pytest.raises(ValueError) as caught:
            parity_report.load_schema(None)
        elapsed = time.monotonic() - started
    finally:
        release.set()

    assert elapsed < 10
    assert URL in str(caught.value)


def test_redirected_schema_fetch_exits_1_without_following_it(
        tmp_path, monkeypatch, capsys, config, write_json, fake_claude):
    requested = []

    class Redirector(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            requested.append(self.path)
            moved = self.path == "/schema.json"
            body = b"" if moved else b'{"properties": {}}'
            self.send_response(301 if moved else 200)
            if moved:
                self.send_header("Location", "/moved.json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            """Keep the server quiet: stderr is under test."""

    fake_claude()
    register = write_json(tmp_path / "register.json", [])
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    server = http.server.HTTPServer(("127.0.0.1", 0), Redirector)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/schema.json"
    monkeypatch.setattr(parity_report, "SCHEMA_URL", url)
    try:
        code = parity_report.main(["--config", str(config), "--register", str(register)])
    finally:
        server.shutdown()
        server.server_close()

    out, err = capsys.readouterr()
    assert (code, out) == (1, "")
    assert url in err
    assert requested == ["/schema.json"]


# --- live components -------------------------------------------------------


def test_finds_hook_scripts_with_their_tokens_as_written(config, write_json, hook_settings):
    settings = hook_settings(
        "python3 ~/.claude/hooks/notify.py --quiet",
        '"$HOME/my hooks/guard.sh" && node $DIR/lint.js',
        'echo "unbalanced /h/broken.mjs',
        "run /h/cache.pyc /h/data.json /h/old.sh.bak /h/tool.ts",
    )
    settings["hooks"]["Stop"] = [{"command": "python3 /h/own.py"}]
    write_json(config / "settings.json", settings)

    assert parity_report.live_components(config) == {
        "notify.py": ["~/.claude/hooks/notify.py"],
        "guard.sh": ["$HOME/my hooks/guard.sh"],
        "lint.js": ["$DIR/lint.js"],
        "broken.mjs": ["/h/broken.mjs"],
        "own.py": ["/h/own.py"],
    }


def test_finds_scripts_next_to_shell_operators_without_the_operators(
        config, write_json, hook_settings):
    write_json(config / "settings.json", hook_settings(
        "python3 /h/semi.py; true",
        "(/h/sub.sh)",
        "/h/amp.sh&&x",
        "/h/redir.py>log",
        "true|~/h/pipe.js",
        '"/h/quoted;name.sh"',
        "echo # /h/after_hash.py",
    ))

    assert parity_report.live_components(config) == {
        "semi.py": ["/h/semi.py"],
        "sub.sh": ["/h/sub.sh"],
        "amp.sh": ["/h/amp.sh"],
        "redir.py": ["/h/redir.py"],
        "pipe.js": ["~/h/pipe.js"],
        "quoted;name.sh": ["/h/quoted;name.sh"],
        "after_hash.py": ["/h/after_hash.py"],
    }


def test_merges_both_settings_files_into_sorted_unique_sources(
        config, write_json, hook_settings):
    write_json(config / "settings.json",
               hook_settings("python3 /z/notify.py", "python3 /m/notify.py"))
    write_json(config / "settings.local.json",
               hook_settings("python3 /a/notify.py", "python3 /z/notify.py", "/l/local.sh"))

    assert parity_report.live_components(config) == {
        "notify.py": ["/a/notify.py", "/m/notify.py", "/z/notify.py"],
        "local.sh": ["/l/local.sh"],
    }


def test_finds_only_workflow_files_directly_in_the_workflows_dir(config):
    workflows = config / "workflows"
    (workflows / "nested").mkdir(parents=True)
    (workflows / "folder.workflow.js").mkdir()
    for name in ("fanout.workflow.js", "triage.workflow.js", "helper.js",
                 "fanout.workflow.js.bak", "nested/deep.workflow.js"):
        (workflows / name).write_text("")

    assert parity_report.live_components(config) == {
        name: [str(workflows / name)]
        for name in ("fanout.workflow.js", "triage.workflow.js")
    }


def test_never_enumerates_plugin_hooks_or_plugin_workflows(config, write_json, hook_settings):
    plugin = config / "plugins" / "cache" / "aegis"
    write_json(plugin / "hooks" / "hooks.json", hook_settings("python3 /p/plugin_hook.py"))
    write_json(plugin / "settings.json", hook_settings("python3 /p/plugin_setting.py"))
    write_json(plugin / "workflows" / "plugin.workflow.js", {})
    write_json(config / "settings.json", hook_settings("python3 /h/mine.py"))

    assert parity_report.live_components(config) == {"mine.py": ["/h/mine.py"]}


@pytest.mark.parametrize("settings", [None, {}, {"model": "opus"}, {"hooks": {}}])
def test_config_without_hooks_or_workflows_has_no_live_components(
        config, write_json, settings):
    if settings is not None:
        write_json(config / "settings.json", settings)

    assert parity_report.live_components(config) == {}


def test_skips_wrongly_shaped_hook_nodes_and_keeps_the_valid_ones(config, write_json):
    good = {"hooks": [None, "x.py", {"command": 5}, {"type": "command"},
                      {"command": "python3 /h/good.py"}]}
    write_json(config / "settings.json", {"hooks": {
        "PreToolUse": "python3 /h/text.py",
        "Stop": ["python3 /h/entry.py", None, {"hooks": "python3 /h/str.py"},
                 {"command": ["/h/list.py"]}, good],
        "Notification": None,
    }})
    write_json(config / "settings.local.json", {"hooks": ["python3 /h/list_root.py"]})

    assert parity_report.live_components(config) == {"good.py": ["/h/good.py"]}


@pytest.mark.parametrize("name", ["settings.json", "settings.local.json"])
@pytest.mark.parametrize("content", [*BAD_FILES.values(), b"[]"],
                         ids=[*BAD_FILES.keys(), "list-root"])
def test_rejects_an_unusable_settings_file_and_names_it(config, name, content):
    path = config / name
    path.write_bytes(content)

    with pytest.raises(ValueError) as caught:
        parity_report.live_components(config)

    assert str(caught.value).startswith(f"{path}: ")


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read every file")
@pytest.mark.parametrize("name", ["settings.json", "settings.local.json"])
def test_unreadable_settings_file_is_an_error(config, write_json, hook_settings, name):
    path = write_json(config / name, hook_settings("python3 /h/hidden.py"))
    path.chmod(0)
    try:
        with pytest.raises(OSError) as caught:
            parity_report.live_components(config)
    finally:
        path.chmod(0o600)

    assert str(path) in str(caught.value)


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read every directory")
def test_unreadable_workflows_dir_is_an_error(config):
    workflows = config / "workflows"
    workflows.mkdir()
    (workflows / "hidden.workflow.js").write_text("")
    workflows.chmod(0)
    try:
        with pytest.raises(OSError) as caught:
            parity_report.live_components(config)
    finally:
        workflows.chmod(0o700)

    assert str(workflows) in str(caught.value)


# --- availability ----------------------------------------------------------

SCHEMA = {"properties": {
    "autoMode": {},
    "disableWorkflowsNow": {"type": "boolean"},
    "env": {"properties": {"CLAUDE_CRON": {}, "CLAUDE_TELEMETRY_URL": {"type": "string"}}},
}}


@pytest.mark.parametrize("probes, expected", [
    ({"setting": "autoMode"}, True),
    ({"setting": "disableWorkflowsNow"}, True),
    ({"setting": "disableWorkflows"}, False),
    ({"setting": "CLAUDE_CRON"}, False),
    ({"env": "CLAUDE_CRON"}, True),
    ({"env": "CLAUDE_TELEMETRY_URL"}, True),
    ({"env": "CLAUDE_TELEMETRY"}, False),
    ({"env": "autoMode"}, False),
    ({"min_version": "2.1.119"}, True),
    ({"min_version": "2.1.9"}, True),
    ({"min_version": "2.1.120"}, False),
    ({"min_version": "10.0.0"}, False),
    ({"setting": "autoMode", "env": "CLAUDE_CRON", "min_version": "2.1.0"}, True),
    ({"setting": "missing", "env": "CLAUDE_CRON", "min_version": "2.1.0"}, False),
    ({"setting": "autoMode", "env": "MISSING", "min_version": "2.1.0"}, False),
    ({"setting": "autoMode", "env": "CLAUDE_CRON", "min_version": "3.0.0"}, False),
    ({}, False),
])
def test_twin_is_available_only_when_every_declared_probe_passes(probes, expected):
    entry = {"component": "a.py", "twin": "A", "verdict": "partial", **probes}

    assert parity_report.is_available(entry, SCHEMA, (2, 1, 119)) is expected


@pytest.mark.parametrize("version, expected", [
    ((2, 2, 0), True),
    ((3, 0, 0), True),
    ((2, 0, 200), False),
    ((1, 9, 200), False),
])
def test_minimum_version_compares_whole_versions_not_single_parts(version, expected):
    entry = {"component": "a.py", "twin": "A", "verdict": "partial",
             "min_version": "2.1.119"}

    assert parity_report.is_available(entry, SCHEMA, version) is expected


@pytest.mark.parametrize("properties", [
    {},
    {"env": None},
    {"env": ["E_VAR"]},
    {"env": {"type": "object"}},
    {"env": {"properties": ["E_VAR"]}},
    {"env": {"properties": "E_VAR"}},
])
def test_env_probe_fails_when_the_schema_has_no_usable_env_block(properties):
    entry = {"component": "a.py", "twin": "A", "verdict": "partial", "env": "E_VAR"}

    assert parity_report.is_available(entry, {"properties": properties}, (2, 1, 0)) is False
