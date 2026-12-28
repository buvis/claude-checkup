"""Tests for tombstones: the fix manifest, --manifest, and fix_findings applying it."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "fix-findings" / "scripts"))

import fix_findings
import tombstones

TODAY = date(2026, 12, 1)
EMPTY = {"version": 1, "actions": []}


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    """Isolated HOME, config and project dirs; the env config dir is a decoy."""
    root = tmp_path.resolve()
    dirs = {name: root / name for name in ("home", "cfg", "project")}
    for path in (*dirs.values(), dirs["cfg"] / "hooks", dirs["cfg"] / "skills"):
        path.mkdir()
    monkeypatch.setenv("HOME", str(dirs["home"]))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(root / "decoy"))
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    return SimpleNamespace(**dirs, root=root, hooks=dirs["cfg"] / "hooks",
                           register=root / "state" / "tombstones.json")


def _entry(*artifacts, name="pidash", decided_on="2026-07-13"):
    return {"name": name, "decided_on": decided_on, "successor": "tracon",
            "artifacts": [str(a) for a in artifacts]}


def _register(env, *entries) -> None:
    env.register.parent.mkdir(exist_ok=True)
    env.register.write_text(json.dumps(list(entries)))


def _hook(command: str, *args: str) -> dict:
    hook = {"type": "command", "command": command}
    return {**hook, "args": list(args)} if args else hook


def _settings(path: Path, events: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    hooks = {event: [{"matcher": "", "hooks": entries}] for event, entries in events.items()}
    path.write_text(json.dumps({"hooks": hooks}))
    return path


def _file(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# {path.name}\n")
    return path


def _build(env, today=TODAY) -> dict:
    return tombstones.build_manifest(env.register, env.cfg, env.project, today)


def _removal(settings, event, raw, dead="pidash: dead since 2026-07-13") -> dict:
    return {"action": "remove-settings-entry",
            "target": {"file": str(settings), "event": event},
            "source_finding": f"{dead}, remove each {event} hook that matches {raw}"}


def _move(path, dead="pidash: dead since 2026-07-13") -> dict:
    return {"action": "trash-path", "target": str(path), "source_finding": dead}


def _argv(env) -> list[str]:
    return ["--register", str(env.register), "--config-dir", str(env.cfg),
            "--project-dir", str(env.project)]


def _files(root: Path) -> dict:
    """Each file and folder below root, without the journal and empty trash folders."""
    found = {}
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root)
        if name.name == "checkup-undo-log.md":
            continue
        if path.is_file():
            found[str(name)] = path.read_bytes()
        elif "_checkup_trash" not in name.parts:
            found[str(name)] = None
    return found


# --- build_manifest ---------------------------------------------------------


def test_survivors_give_one_sorted_move_each_and_near_misses_give_none(env):
    old, new = _file(env.hooks / "b-old.py"), _file(env.hooks / "a-new.py")
    _file(env.hooks / "b-old.pyc")
    lamp = _file(env.hooks / "c-lamp.sh")
    _register(env, _entry(old, env.hooks / "gone.py"),
              _entry(lamp, new, name="lantern", decided_on="2026-03-01"))
    lantern = "lantern: dead since 2026-03-01"

    assert _build(env) == {"version": 1, "actions": [
        _move(new, lantern), _move(old), _move(lamp, lantern)]}


def test_two_tombstones_of_one_path_give_two_moves_in_register_order(env):
    old = _file(env.hooks / "old.py")
    _register(env, _entry(old, name="zeta"), _entry(old, name="alpha"))

    assert _build(env)["actions"] == [
        _move(old, "zeta: dead since 2026-07-13"),
        _move(old, "alpha: dead since 2026-07-13")]


def test_settings_entries_come_first_in_register_order_then_settings_order(env):
    old, lamp = _file(env.hooks / "old.py"), _file(env.hooks / "a-lamp.py")
    main = _settings(env.cfg / "settings.json", {
        "Stop": [_hook(f"python3 {lamp}")], "PreToolUse": [_hook(f"python3 {old}")]})
    local = _settings(env.project / ".claude/settings.local.json",
                      {"SessionEnd": [_hook("python3", str(old))]})
    _register(env, _entry(old), _entry(lamp, name="lantern", decided_on="2026-03-01"))
    lantern = "lantern: dead since 2026-03-01"

    assert _build(env)["actions"] == [
        _removal(main, "PreToolUse", old), _removal(local, "SessionEnd", old),
        _removal(main, "Stop", lamp, lantern),
        _move(lamp, lantern), _move(old)]


def test_several_matching_hooks_of_one_event_give_one_entry(env):
    old = env.hooks / "old.py"
    settings = _settings(env.cfg / "settings.json", {
        "Stop": [_hook(f"python3 {old}"), _hook(f"bash {old} --again"),
                 _hook(f"python3 {old}c")],
        "Start": [_hook(str(old))],
        "End": [_hook(f"{old}.bak")]})
    _register(env, _entry(old))

    assert _build(env)["actions"] == [
        _removal(settings, "Stop", old), _removal(settings, "Start", old)]


def test_hooks_of_one_event_matching_two_artifacts_give_one_entry_per_artifact(env):
    old, lamp = env.hooks / "old.py", env.hooks / "lamp.py"
    settings = _settings(env.cfg / "settings.json", {"Stop": [
        _hook(f"python3 {lamp}"), _hook(f"python3 {old}"), _hook(f"bash {lamp} --again")]})
    _register(env, _entry(old, lamp))

    assert _build(env)["actions"] == [
        _removal(settings, "Stop", lamp), _removal(settings, "Stop", old)]


def test_identical_register_entries_give_each_action_once(env):
    old = _file(env.hooks / "old.py")
    settings = _settings(env.cfg / "settings.json", {"Stop": [_hook(f"python3 {old}")]})
    _register(env, _entry(old), _entry(old))

    assert _build(env)["actions"] == [_removal(settings, "Stop", old), _move(old)]


@pytest.mark.parametrize("first, second", [
    ("$CLAUDE_CONFIG_DIR/hooks/*pidash*", "$CLAUDE_CONFIG_DIR/hooks/pidash.py"),
    ("$CLAUDE_CONFIG_DIR/hooks/pidash.py", "$CLAUDE_CONFIG_DIR/hooks/*pidash*"),
])
def test_entry_names_the_first_matching_artifact_as_the_register_writes_it(
        env, first, second):
    old = _file(env.hooks / "pidash.py")
    settings = _settings(env.cfg / "settings.json", {"Stop": [_hook(f"python3 {old}")]})
    _register(env, _entry("/nowhere/x", first, second))

    assert _build(env)["actions"] == [_removal(settings, "Stop", first), _move(old)]


def test_bare_name_artifact_gives_settings_entries_and_no_move(env):
    _file(env.hooks / "pidash-notify")
    settings = _settings(env.cfg / "settings.json",
                         {"Stop": [_hook("/opt/bin/pidash-notify --now")]})
    _register(env, _entry("pidash*"))

    assert _build(env)["actions"] == [_removal(settings, "Stop", "pidash*")]


@pytest.mark.parametrize("content", [
    None, "", " \n\t\n", "[]",
    json.dumps([_entry("/nowhere/old.py", "/nowhere/*.sh", "nothing*")]),
])
def test_missing_empty_or_survivor_free_register_gives_no_action(env, content):
    _settings(env.cfg / "settings.json", {"Stop": [_hook("python3 /hooks/live.py")]})
    if content is not None:
        env.register.parent.mkdir()
        env.register.write_text(content)

    assert _build(env) == EMPTY


def test_malformed_entry_is_left_out_and_the_valid_ones_count(env):
    old, new = _file(env.hooks / "old.py"), _file(env.hooks / "new.py")
    _register(env, _entry(old), {"name": "broken", "artifacts": [str(old)]}, "text",
              _entry(new, name="lantern"))

    assert _build(env)["actions"] == [
        _move(new, "lantern: dead since 2026-07-13"), _move(old)]


@pytest.mark.parametrize("content", ["{broken", "{}", '"text"'])
def test_unusable_register_raises_register_error(env, content):
    env.register.parent.mkdir()
    env.register.write_text(content)

    with pytest.raises(tombstones.RegisterError):
        _build(env)


def test_relative_dirs_give_absolute_paths(env, monkeypatch):
    old = _file(env.hooks / "old.py")
    local = _file(env.project / ".claude/hooks/own.py")
    main = _settings(env.cfg / "settings.json", {"Stop": [_hook(f"python3 {old}")]})
    project = _settings(env.project / ".claude/settings.json",
                        {"Start": [_hook(f"python3 {local}")]})
    raw = ("$CLAUDE_CONFIG_DIR/hooks/old.py", "$CLAUDE_PROJECT_DIR/.claude/hooks/own.py")
    _register(env, _entry(*raw))
    monkeypatch.chdir(env.root)

    manifest = tombstones.build_manifest(
        env.register, Path("cfg"), Path("project"), TODAY)

    assert manifest["actions"] == [
        _removal(main, "Stop", raw[0]), _removal(project, "Start", raw[1]),
        _move(old), _move(local)]


def test_today_changes_nothing_in_the_manifest(env):
    old = _file(env.hooks / "old.py")
    _settings(env.cfg / "settings.json", {"Stop": [_hook(str(old))]})
    _register(env, _entry(old))

    assert _build(env, date(2026, 7, 14)) == _build(env, date(2031, 1, 1))


def test_manifest_holds_no_command_text(env):
    old = env.hooks / "old.py"
    settings = _settings(env.cfg / "settings.json", {
        "Stop": [_hook(f"TOKEN=s3cr3t-one python3 {old} --key s3cr3t-two")],
        "Start": [_hook("python3", str(old), "TOKEN=s3cr3t-three", "--marker-arg")]})
    _file(old)
    _register(env, _entry(old))

    manifest = _build(env)

    assert manifest["actions"] == [
        _removal(settings, "Stop", old), _removal(settings, "Start", old), _move(old)]
    text = json.dumps(manifest)
    for secret in ("s3cr3t", "TOKEN", "--key", "--marker-arg", "python3"):
        assert secret not in text


# --- --manifest -------------------------------------------------------------


@pytest.mark.parametrize("by_flag", [True, False])
def test_manifest_flag_prints_only_parsable_json_and_touches_no_file(
        env, monkeypatch, capsys, by_flag):
    old = _file(env.hooks / "old.py")
    settings = _settings(env.cfg / "settings.json", {"Stop": [_hook(str(old))]})
    _register(env, _entry(old))
    args = ["--register", str(env.register)]
    if by_flag:
        args += ["--config-dir", str(env.cfg), "--project-dir", str(env.project)]
    else:
        monkeypatch.chdir(env.project)
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(env.cfg))
    before = _files(env.root)

    code = tombstones.main([*args, "--manifest"])
    out, err = capsys.readouterr()

    assert (code, err) == (0, "")
    assert json.loads(out) == {"version": 1, "actions": [
        _removal(settings, "Stop", old), _move(old)]}
    assert [a.target for a in fix_findings.parse_manifest(out)] == [
        {"file": str(settings), "event": "Stop"}, str(old)]
    assert _files(env.root) == before
    assert tombstones.main(args) == 0
    report = capsys.readouterr().out
    expected = tombstones.run(env.register, env.cfg, env.project, date.today())
    assert report.rstrip("\n") == expected.rstrip("\n")


def test_manifest_flag_without_survivors_prints_an_empty_manifest(env, capsys):
    _register(env, _entry(env.hooks / "gone.py"))

    assert tombstones.main([*_argv(env), "--manifest"]) == 0
    assert json.loads(capsys.readouterr().out) == EMPTY


def test_manifest_flag_with_an_unusable_register_fails_as_the_report_does(env, capsys):
    env.register.parent.mkdir()
    env.register.write_text("{broken")
    assert tombstones.main(_argv(env)) == 1
    today = capsys.readouterr()

    code = tombstones.main([*_argv(env), "--manifest"])
    out, err = capsys.readouterr()

    assert (code, out, err) == (1, "", today.err)
    assert len(err.splitlines()) == 1


def test_path_that_stdout_cannot_encode_stays_exact_in_the_manifest(env):
    old = _file(env.hooks / "\u00f6ld-\u2603.py")
    _register(env, _entry(old, name="pid\u00e4sh"))
    script = Path(__file__).parent / "tombstones.py"

    done = subprocess.run(
        [sys.executable, str(script), *_argv(env), "--manifest"],
        capture_output=True, timeout=60, check=False,
        env={**os.environ, "PYTHONIOENCODING": "ascii"})

    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["actions"] == [
        _move(old, "pid\u00e4sh: dead since 2026-07-13")]


# --- --manifest with a check that could not finish ----------------------------


def _partial_manifest(env, capsys) -> tuple[list[dict], list[str]]:
    """(actions, stderr lines) of a --manifest call that exits 0."""
    code = tombstones.main([*_argv(env), "--manifest"])
    out, err = capsys.readouterr()
    assert code == 0
    return json.loads(out)["actions"], err.splitlines()


def test_manifest_flag_names_a_settings_file_it_cannot_read(env, capsys):
    old = _file(env.hooks / "old.py")
    settings = _settings(env.cfg / "settings.json", {"Stop": [_hook(f"python3 {old}")]})
    broken = _file(env.project / ".claude/settings.local.json")
    _register(env, _entry(old))

    actions, lines = _partial_manifest(env, capsys)

    assert actions == [_removal(settings, "Stop", old), _move(old)]
    assert lines == [f"audit-tombstones: tombstone check incomplete: cannot read {broken}"]


def test_manifest_flag_names_a_too_long_command_once_and_without_its_text(env, capsys):
    old = _file(env.hooks / "old.py")
    long = f"TOKEN=s3cr3t python3 {old} " + "x" * tombstones.MAX_COMMAND
    settings = _settings(env.cfg / "settings.json",
                         {"Stop": [_hook(long), _hook(f"{long} --again")]})
    _register(env, _entry(old))

    actions, lines = _partial_manifest(env, capsys)

    assert actions == [_removal(settings, "Stop", old), _move(old)]
    assert lines == ["audit-tombstones: tombstone check incomplete: "
                     f"command too long in {settings} (Stop)"]


@pytest.mark.parametrize("limit, suffix, problem, kept", [
    ("MAX_ENTRIES", "*.none", "search budget exhausted", 0),
    ("MAX_MATCHES", "*.sh", "more than 1 matches", 1),
])
def test_manifest_flag_names_a_stopped_search_once_for_two_tombstones(
        env, monkeypatch, capsys, limit, suffix, problem, kept):
    old = _file(env.hooks / "old.py")
    matches = {str(_file(env.hooks / name)) for name in ("a.sh", "b.sh")}
    for number in range(30):
        _file(env.hooks / f"filler-{number}.txt")
    raw = f"$CLAUDE_CONFIG_DIR/hooks/{suffix}"
    _register(env, _entry(raw, name="zeta"), _entry(raw, name="alpha"), _entry(old))
    # Enough entries for the literal path, too few for the wildcard search.
    value = len(old.parts) + 5 if limit == "MAX_ENTRIES" else 1
    monkeypatch.setattr(tombstones, limit, value)

    actions, lines = _partial_manifest(env, capsys)

    assert _move(old) in actions
    others = [action for action in actions if action != _move(old)]
    assert len(others) == 2 * kept
    assert len({action["target"] for action in others}) == kept
    assert {action["target"] for action in others} <= matches
    assert lines == [f"audit-tombstones: tombstone check incomplete: {problem}: {raw}"]


def test_manifest_flag_names_a_malformed_entry_as_the_report_does(env, capsys):
    old = _file(env.hooks / "old.py")
    _register(env, _entry(old), {"name": "broken", "artifacts": [str(old)]})
    assert tombstones.main(_argv(env)) == 0
    shown = [line for line in capsys.readouterr().out.splitlines()
             if "malformed tombstone #2: " in line]
    assert len(shown) == 1
    title = shown[0].split("] ", 1)[1].split(f" ({env.register}", 1)[0]

    actions, lines = _partial_manifest(env, capsys)

    assert actions == [_move(old)]
    assert lines == [f"audit-tombstones: {title}"]


# --- end to end with fix_findings -------------------------------------------


def _manifest_actions(env, capsys) -> list:
    assert tombstones.main([*_argv(env), "--manifest"]) == 0
    return fix_findings.parse_manifest(capsys.readouterr().out)


def _apply(env, capsys, actions) -> list[str]:
    now = datetime.now(timezone.utc)
    fix_findings.run(actions, env.cfg, env.project, now, True)
    return capsys.readouterr().out.splitlines()


def _by_hand(lines: list[str]) -> list[tuple]:
    """(action, target) of each line below `apply by hand:`."""
    items = []
    for line in lines[lines.index("apply by hand:") + 1:]:
        if line.startswith("- "):
            action, rest = line[2:].split(" ", 1)
            items.append((action, json.JSONDecoder().raw_decode(rest)[0]))
    return items


def test_disk_survivors_are_moved_by_the_run_and_restored_by_undo(env, capsys):
    old = _file(env.hooks / "old.py")
    skill = env.cfg / "skills" / "pidash"
    skill.mkdir()
    (skill / "SKILL.md").write_text("---\nname: pidash\ndescription: text\n---\n")
    _file(env.hooks / "keep.py")
    _settings(env.cfg / "settings.json", {"Stop": [_hook("python3 /hooks/live.py")]})
    _register(env, _entry("$CLAUDE_CONFIG_DIR/hooks/old.py", skill))
    before = _files(env.cfg)

    lines = _apply(env, capsys, _manifest_actions(env, capsys))

    assert lines[-1] == "applied 2, nothing to do 0, by hand 0"
    assert not old.exists() and not skill.exists()
    assert (env.hooks / "keep.py").exists()
    assert lines[0].startswith("run id: ")
    run_id = lines[0][len("run id: "):]
    assert fix_findings.undo(run_id, env.cfg, env.project) == 0
    assert _files(env.cfg) == before


def test_registered_survivor_is_by_hand_until_its_hook_entry_is_gone(env, capsys):
    old = _file(env.hooks / "old.py")
    settings = _settings(env.cfg / "settings.json",
                         {"Stop": [_hook(f"python3 {old}")]})
    _register(env, _entry(old))
    before = _files(env.cfg)

    lines = _apply(env, capsys, _manifest_actions(env, capsys))

    assert lines[-1] == "applied 0, nothing to do 0, by hand 2"
    assert _by_hand(lines) == [
        ("remove-settings-entry", {"file": str(settings), "event": "Stop"}),
        ("trash-path", str(old))]
    assert _files(env.cfg) == before

    _settings(settings, {})
    actions = _manifest_actions(env, capsys)
    assert [(a.action, a.target) for a in actions] == [("trash-path", str(old))]
    assert _apply(env, capsys, actions)[-1] == "applied 1, nothing to do 0, by hand 0"
    assert not old.exists()
