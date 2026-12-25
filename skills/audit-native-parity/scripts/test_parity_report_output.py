"""Tests for parity_report output: build_report, text, JSON and exit codes."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys

import parity_report
import pytest

VERSION = (2, 1, 357)
SCHEMA = {"properties": {
    "agentPushNotifEnabled": {"type": "boolean"},
    "disableWorkflows": {"type": "boolean"},
    "env": {"properties": {"CRON_VAR": {}}},
}}
FULL = {"component": "notify.py", "twin": "push setting", "verdict": "full",
        "setting": "agentPushNotifEnabled"}
PARTIAL = {"component": "fanout.workflow.js", "twin": "Workflow tool",
           "verdict": "partial", "setting": "disableWorkflows"}
ABSENT = {"component": "cost.py", "twin": "telemetry", "verdict": "full",
          "setting": "agentPushNotif"}
NO_TWIN = {"component": "own.sh", "twin": None, "verdict": "none"}
KEPT = {"component": "x.py", "twin": "T", "verdict": "none",
        "setting": "disableWorkflows"}
LABEL = {"component": "cron loop", "twin": "native cron", "verdict": "partial",
         "env": "CRON_VAR"}
HINT = "add artifact globs before tracking this tombstone"


def _finding(severity: str, title: str, fix: str = "", file=None) -> dict:
    return {"severity": severity, "title": title, "fix": fix, "file": file,
            "line": None, "audit": "native-parity"}


def _tombstone(component: str, twin: str, artifacts: list) -> dict:
    return {"name": component, "decided_on": "<date of fold>", "successor": twin,
            "artifacts": artifacts}


def _rows(out: str) -> dict:
    """Map the first cell of every six-cell table line to its other cells."""
    rows = {}
    for line in out.splitlines():
        cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip())]
        if line.strip().startswith("|"):
            cells = cells[1:-1]
        if len(cells) == 6:
            rows[cells[0]] = cells[1:]
    return rows


@pytest.fixture
def run(tmp_path, config, write_json, fake_claude, capsys):
    """Run main() on fixture files; returns (exit code, stdout, stderr)."""

    def _run(register: list, *flags: str) -> tuple:
        fake_claude()
        code = parity_report.main([
            "--config", str(config),
            "--register", str(write_json(tmp_path / "register.json", register)),
            "--schema", str(write_json(tmp_path / "schema.json", SCHEMA)),
            *flags])
        out, err = capsys.readouterr()
        return code, out, err

    return _run


# --- build_report ----------------------------------------------------------


def test_report_classifies_every_registered_component_in_register_order():
    live = {"notify.py": ["/a/notify.py", "/b/notify.py"], "own.sh": ["/h/own.sh"],
            "fanout.workflow.js": ["/w/fanout.workflow.js"], "cost.py": ["/h/cost.py"],
            "x.py": ["/h/x.py"]}

    report = parity_report.build_report(
        [PARTIAL, FULL, ABSENT, NO_TWIN, KEPT, LABEL], live, SCHEMA, VERSION)

    def row(entry, available, is_live, verdict, recommendation, tombstone=None):
        return {"component": entry["component"], "twin": entry["twin"],
                "available": available, "live": is_live, "verdict": verdict,
                "recommendation": recommendation, "tombstone": tombstone}

    assert report["audit"] == "native-parity"
    assert report["claude_version"] == "2.1.357"
    assert report["unclassified"] == []
    assert report["components"] == [
        row(PARTIAL, True, True, "partial", "stop-extending"),
        row(FULL, True, True, "full", "fold", _tombstone(
            "notify.py", "push setting", ["/a/notify.py", "/b/notify.py"])),
        row(ABSENT, False, True, "none", "keep"),
        row(NO_TWIN, False, True, "none", "keep"),
        row(KEPT, True, True, "none", "keep"),
        row(LABEL, True, None, "partial", "stop-extending"),
    ]
    assert report["findings"] == [
        _finding("LOW", "fold candidate: notify.py -> push setting",
                 "Fold it into push setting; record the tombstone."),
        _finding("LOW", "stop extending: cron loop has a partial twin in native cron",
                 "Add no new features; use native cron for new needs."),
        _finding("LOW",
                 "stop extending: fanout.workflow.js has a partial twin in Workflow tool",
                 "Add no new features; use Workflow tool for new needs."),
    ]


def test_empty_register_and_config_give_an_empty_report():
    assert parity_report.build_report([], {}, {"properties": {}}, (3, 0, 1)) == {
        "audit": "native-parity", "claude_version": "3.0.1",
        "components": [], "unclassified": [], "findings": []}


def test_reports_unregistered_live_names_sorted_as_unclassified():
    live = {"zeta.sh": ["/z/zeta.sh"], "my-notify.py": ["/a/my-notify.py", "/b/my-notify.py"],
            "notify.py": ["/h/notify.py"]}

    report = parity_report.build_report([FULL], live, SCHEMA, VERSION)

    assert report["unclassified"] == [
        {"component": "my-notify.py", "sources": ["/a/my-notify.py", "/b/my-notify.py"]},
        {"component": "zeta.sh", "sources": ["/z/zeta.sh"]},
    ]
    fix = "Add it to the parity register."
    assert report["findings"][1:] == [
        _finding("INFO", "unclassified bespoke component: my-notify.py", fix,
                 "/a/my-notify.py"),
        _finding("INFO", "unclassified bespoke component: zeta.sh", fix, "/z/zeta.sh"),
    ]
    assert report["findings"][0]["severity"] == "LOW"


def test_registered_script_missing_from_config_is_info_and_never_low():
    report = parity_report.build_report([FULL, PARTIAL, ABSENT, NO_TWIN], {}, SCHEMA, VERSION)

    assert [row["live"] for row in report["components"]] == [False] * 4
    assert [row["recommendation"] for row in report["components"]] == [
        "fold", "stop-extending", "keep", "keep"]
    assert report["components"][0]["tombstone"] == _tombstone("notify.py", "push setting", [])
    prefix = "registered component not found in the config surface: "
    assert report["findings"] == [
        _finding("INFO", prefix + "fanout.workflow.js",
                 "If it still runs, for example from a dispatcher: "
                 "add no new features; use Workflow tool for new needs."),
        _finding("INFO", prefix + "notify.py",
                 "If it still runs, for example from a dispatcher: "
                 "fold it into push setting; record the tombstone."),
    ]


def test_not_live_fix_follows_each_rows_recommendation_and_twin_and_skips_keep_rows():
    register = [FULL, {**FULL, "component": "gone.py", "twin": "other twin"},
                PARTIAL, {**PARTIAL, "component": "old.sh", "twin": "native cron"},
                ABSENT, NO_TWIN, KEPT]

    report = parity_report.build_report(register, {}, SCHEMA, VERSION)

    prefix = "registered component not found in the config surface: "
    lead = "If it still runs, for example from a dispatcher: "
    found = {item["title"]: (item["severity"], item["fix"]) for item in report["findings"]}
    assert len(report["findings"]) == 4
    assert found == {
        prefix + "notify.py": (
            "INFO", lead + "fold it into push setting; record the tombstone."),
        prefix + "gone.py": (
            "INFO", lead + "fold it into other twin; record the tombstone."),
        prefix + "fanout.workflow.js": (
            "INFO", lead + "add no new features; use Workflow tool for new needs."),
        prefix + "old.sh": (
            "INFO", lead + "add no new features; use native cron for new needs."),
    }


@pytest.mark.parametrize("component, live", [
    ("tool.py", False), ("tool.js", False), ("tool.mjs", False), ("tool.sh", False),
    ("tool.workflow.js", False), ("tool", None), ("tool.pyc", None), ("py", None),
])
def test_only_script_names_have_a_detectable_live_state(component, live):
    entry = {**FULL, "component": component}

    report = parity_report.build_report([entry], {}, SCHEMA, VERSION)

    assert report["components"][0]["live"] is live
    assert report["findings"][0]["severity"] == ("INFO" if live is False else "LOW")


# --- main: JSON ------------------------------------------------------------


def test_available_full_twin_is_a_fold_candidate_with_a_named_tombstone(
        config, write_json, hook_settings, run):
    write_json(config / "settings.json", hook_settings("python3 ~/hooks/notify.py"))

    code, out, err = run([FULL], "--json-only")

    report = json.loads(out)
    assert (code, err) == (0, "")
    assert report["components"][0]["tombstone"] == _tombstone(
        "notify.py", "push setting", ["~/hooks/notify.py"])
    assert [item["title"] for item in report["findings"]] == [
        "fold candidate: notify.py -> push setting"]


def test_unregistered_hook_and_workflow_are_reported_as_unclassified(
        config, write_json, hook_settings, run):
    write_json(config / "settings.json", hook_settings("python3 /h/stray.py"))
    workflow = write_json(config / "workflows" / "orphan.workflow.js", {})

    code, out, _ = run([], "--json-only")

    assert code == 0
    assert json.loads(out)["unclassified"] == [
        {"component": "orphan.workflow.js", "sources": [str(workflow)]},
        {"component": "stray.py", "sources": ["/h/stray.py"]},
    ]


def test_defaults_use_the_config_dir_the_shipped_register_and_the_fetched_schema(
        tmp_path, config, monkeypatch, capsys, write_json, hook_settings, fake_claude):
    fake_claude("2.1.400 (Claude Code)\n")
    write_json(config / "settings.json", hook_settings("/h/not_default.py"))
    write_json(tmp_path / "default-cfg" / "settings.json", hook_settings("/h/default.py"))
    monkeypatch.setattr(
        parity_report._OPENER, "open",
        lambda url, data=None, timeout=None: io.BytesIO(b'{"properties": {"autoMode": {}}}'))

    code = parity_report.main(["--json-only"])

    report = json.loads(capsys.readouterr().out)
    assert code == 0
    assert report["claude_version"] == "2.1.400"
    assert [(row["component"], row["available"]) for row in report["components"]] == [
        ("notify.py", False), ("review-fanout.workflow.js", False), ("track_cost.py", False),
        ("autoclaude loop", False), ("warden ask surface", True)]
    assert report["unclassified"] == [
        {"component": "default.py", "sources": ["/h/default.py"]}]


# --- main: text ------------------------------------------------------------


def test_text_report_shows_version_table_and_finding_lines(
        config, write_json, hook_settings, run):
    write_json(config / "settings.json", hook_settings("/h/own.sh", "/h/cost.py", "/h/stray.py"))

    code, out, err = run([PARTIAL, ABSENT, NO_TWIN, LABEL])

    assert (code, err) == (0, "")
    assert "2.1.357" in out.splitlines()[0]
    rows = _rows(out)
    assert rows["component"] == ["twin", "live", "available", "verdict", "recommendation"]
    assert rows["stray.py"] == ["-", "-", "-", "unclassified", "-"]
    shown = {name: rows[name] for name in
             ("fanout.workflow.js", "cost.py", "own.sh", "cron loop")}
    assert shown == {
        "fanout.workflow.js": ["Workflow tool", "no", "yes", "partial", "stop-extending"],
        "cost.py": ["telemetry", "yes", "no", "none", "keep"],
        "own.sh": ["-", "yes", "no", "none", "keep"],
        "cron loop": ["native cron", "-", "yes", "partial", "stop-extending"],
    }
    assert [line for line in out.splitlines() if line.startswith("- [")] == [
        "- [LOW] stop extending: cron loop has a partial twin in native cron"
        " — Add no new features; use native cron for new needs.",
        "- [INFO] registered component not found in the config surface: fanout.workflow.js"
        " — If it still runs, for example from a dispatcher:"
        " add no new features; use Workflow tool for new needs.",
        "- [INFO] unclassified bespoke component: stray.py (/h/stray.py)"
        " — Add it to the parity register.",
    ]
    assert ("Summary: 0 critical, 0 high, 0 medium, 1 low, 2 info; "
            "4 components, 1 unclassified") in out.splitlines()
    assert HINT not in out


def test_text_report_flags_only_the_tombstone_without_artifacts(
        config, write_json, hook_settings, run):
    write_json(config / "settings.json", hook_settings("/h/notify.py"))
    gone = {**FULL, "component": "gone.py", "twin": "other twin"}

    code, out, _ = run([gone, FULL])

    first = json.dumps(_tombstone("gone.py", "other twin", []))
    second = json.dumps(_tombstone("notify.py", "push setting", ["/h/notify.py"]))
    assert code == 0
    assert out.count(HINT) == 1
    assert out.index(first) < out.index(HINT) < out.index(second)


def test_table_cells_escape_pipes_and_flatten_newlines(run):
    code, out, _ = run([{**LABEL, "component": "a|b\nc", "twin": "d|e\nf"}, LABEL])

    rows = _rows(out)  # only lines with exactly six cells
    assert code == 0
    [name] = [name for name in rows if name.startswith("a")]
    assert name.split() == ["a\\|b", "c"]
    assert rows[name][0].split() == ["d\\|e", "f"]
    assert rows[name][1:] == ["-", "yes", "partial", "stop-extending"]
    assert rows["cron loop"][0] == "native cron"


def test_summary_counts_severities_components_and_unclassified(
        config, write_json, hook_settings, run):
    strays = [f"/h/stray{letter}.py" for letter in "abcde"]
    write_json(config / "settings.json", hook_settings(*strays))
    labels = [{**LABEL, "component": f"label {letter}"} for letter in "ab"]

    _, out, _ = run([*labels, NO_TWIN])

    assert ("Summary: 0 critical, 0 high, 0 medium, 2 low, 5 info; "
            "3 components, 5 unclassified") in out.splitlines()


# --- main: stdout encoding -------------------------------------------------


@pytest.fixture
def run_utf8(tmp_path, config, write_json, fake_claude, capsys, monkeypatch):
    """Run main() in text mode on a strict UTF-8 stdout; returns (code, bytes, stderr)."""

    def _run(register: list) -> tuple:
        fake_claude()
        raw = io.BytesIO()
        stdout = io.TextIOWrapper(raw, encoding="utf-8", errors="strict")
        monkeypatch.setattr(sys, "stdout", stdout)
        code = parity_report.main([
            "--config", str(config),
            "--register", str(write_json(tmp_path / "register.json", register)),
            "--schema", str(write_json(tmp_path / "schema.json", SCHEMA))])
        stdout.flush()
        return code, raw.getvalue(), capsys.readouterr().err

    return _run


@pytest.mark.parametrize("label", ["cron \ud800 loop", "tail\udfff"],
                         ids=["high-surrogate", "low-surrogate"])
def test_label_stdout_cannot_encode_exits_1_with_one_stderr_line_and_no_output(
        run_utf8, label):
    code, out, err = run_utf8([FULL, LABEL, {**LABEL, "component": label}])

    assert (code, out) == (1, b"")
    assert len(err.splitlines()) == 1
    assert err.startswith("audit-native-parity: ")
    assert err[len("audit-native-parity: "):].strip()
    assert "Traceback" not in err


@pytest.mark.parametrize("label", ["caf\u00e9 loop", "loop \U0001f501"],
                         ids=["accented", "astral"])
def test_non_ascii_label_is_printed_on_a_strict_utf8_stdout(run_utf8, label):
    code, out, err = run_utf8([{**LABEL, "component": label}])

    assert (code, err) == (0, "")
    assert label in _rows(out.decode("utf-8"))


# --- main: exit codes ------------------------------------------------------


@pytest.mark.parametrize("flags", [[], ["--json-only"]], ids=["text", "json"])
@pytest.mark.parametrize("broken", ["register", "schema", "settings"])
@pytest.mark.parametrize("content", [b"[{,", b'{"x": "\xff"}', b"[" * 100_000],
                         ids=["invalid-json", "not-utf8", "too-deep"])
def test_unparseable_input_exits_1_with_one_stderr_line_naming_the_file(
        tmp_path, config, write_json, fake_claude, capsys, flags, broken, content):
    fake_claude()
    paths = {
        "register": write_json(tmp_path / "register.json", [FULL]),
        "schema": write_json(tmp_path / "schema.json", SCHEMA),
        "settings": write_json(config / "settings.json", {}),
    }
    paths[broken].write_bytes(content)

    code = parity_report.main([
        "--config", str(config), "--register", str(paths["register"]),
        "--schema", str(paths["schema"]), *flags])

    out, err = capsys.readouterr()
    assert (code, out) == (1, "")
    assert len(err.splitlines()) == 1
    prefix = f"audit-native-parity: {paths[broken]}: "
    assert err.startswith(prefix)
    assert err[len(prefix):].strip()


@pytest.mark.parametrize("missing", ["register", "schema"])
def test_missing_input_file_exits_1_and_names_the_file(
        tmp_path, config, write_json, fake_claude, capsys, missing):
    fake_claude()
    paths = {
        "register": write_json(tmp_path / "register.json", [FULL]),
        "schema": write_json(tmp_path / "schema.json", SCHEMA),
    }
    paths[missing].unlink()

    code = parity_report.main([
        "--config", str(config), "--register", str(paths["register"]),
        "--schema", str(paths["schema"])])

    out, err = capsys.readouterr()
    assert (code, out) == (1, "")
    assert len(err.splitlines()) == 1
    assert err.startswith("audit-native-parity: ")
    assert str(paths[missing]) in err


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read every file")
@pytest.mark.parametrize("name", ["settings.json", "settings.local.json"])
def test_unreadable_settings_file_exits_1_and_names_the_file(
        config, write_json, hook_settings, run, name):
    path = write_json(config / name, hook_settings("/h/notify.py"))
    path.chmod(0)
    try:
        code, out, err = run([FULL])
    finally:
        path.chmod(0o600)

    assert (code, out) == (1, "")
    assert len(err.splitlines()) == 1
    assert err.startswith("audit-native-parity: ")
    assert str(path) in err


@pytest.mark.parametrize("cli", [
    {"error": subprocess.CalledProcessError(1, ["claude", "--version"], "", "a\nb")},
    {"error": subprocess.TimeoutExpired(["claude", "--version"], 30)},
    {"error": FileNotFoundError(2, "No such file or directory", "claude")},
    {"stdout": "no version\nin here\n"},
], ids=["exit-1", "timeout", "no-binary", "no-version"])
def test_failed_version_lookup_exits_1_with_one_stderr_line(
        tmp_path, config, write_json, fake_claude, capsys, cli):
    fake_claude(**cli)

    code = parity_report.main([
        "--config", str(config),
        "--register", str(write_json(tmp_path / "register.json", [FULL])),
        "--schema", str(write_json(tmp_path / "schema.json", SCHEMA))])

    out, err = capsys.readouterr()
    assert (code, out) == (1, "")
    assert len(err.splitlines()) == 1
    assert re.match(r"audit-native-parity: \S", err)
