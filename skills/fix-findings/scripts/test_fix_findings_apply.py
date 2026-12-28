"""Tests for fix_findings --apply: the trash moves, a failed step, the command line.

The by-hand checks have their own tests with --plan; here a few of them show that the
apply decides in the same way, just before each move. The helpers without a leading
underscore are shared with test_fix_findings_apply_journal.py.
A test name must not hold a stem of a fixture file: pytest puts the name into `tmp_path`.
"""

from __future__ import annotations

import errno
import json
import os
import re
import stat
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from fix_findings import ACTIONS, Action, journal_line, main, run, trash_path
from test_fix_findings_checks import (EARLIER, LOCATIONS, NOT_CHECKED, NOW, RUN_ID, Outcome,
                                      Place, as_action, hook_settings, link, make_place,
                                      manifest_text, not_as_root, planner, skill_text,
                                      snapshot, write)

LATER = datetime(2027, 1, 1, 0, 30, 0, 7, tzinfo=timezone(timedelta(hours=1)))
LATER_ID = "2026-12-31T23:30:00.000007Z"
CAN_BE_MISSING = "this journal line can be missing, add it if it is not there:"
OLD_ENTRY = f"- {EARLIER} | note | nothing moved"


# --- helpers ----------------------------------------------------------------


@pytest.fixture
def place(tmp_path, monkeypatch):
    return make_place(tmp_path, monkeypatch)


@pytest.fixture
def plan(place, capsys):
    return planner(place, capsys)


@pytest.fixture
def banner(place):
    return write(place.config / "hooks/old_banner.sh", "echo old\n")


@pytest.fixture
def apply(place, capsys):
    return applier(place, capsys)


def applier(place: Place, capsys):
    """`run` with `execute=True`, which must leave each settings file as it is."""
    def run_apply(*items, now=NOW) -> Outcome:
        before = _settings(place)
        code = run([as_action(item) for item in items], place.config, place.project, now, True)
        captured = capsys.readouterr()
        assert _settings(place) == before
        return Outcome(code, captured.out, captured.err)
    return run_apply


def _settings(place: Place) -> list:
    found = snapshot(place.root)
    return [found.get(str(place.root / name)) for name in LOCATIONS]


def journal_text(place: Place, *sources: object, run_id: str = RUN_ID) -> str:
    return "".join(
        journal_line(run_id, str(source), trash_path(place.config, run_id, str(source))) + "\n"
        for source in sources)


def assert_moved(place: Place, before: dict, *sources: object, tried: tuple = (),
                 run_id: str = RUN_ID, journal: bytes | None = None) -> None:
    """Only `sources` moved, each with all that is below it; the rest is as before.

    The journal holds its old bytes and one line for each source, or exactly `journal`.
    New folders are fine only on the way to a trash path.
    """
    expected = {}
    for path, content in before.items():
        for source in map(str, sources):
            if path == source or path.startswith(f"{source}/"):
                path = trash_path(place.config, run_id, source) + path[len(source):]
        expected[path] = content
    folders = {str(folder) for source in (*sources, *tried)
               for folder in Path(trash_path(place.config, run_id, str(source))).parents}
    _, old = expected.pop(str(place.journal), (None, b""))
    after = snapshot(place.root)
    _, stored = after.pop(str(place.journal), (None, b""))
    if journal is None:
        gap = b"\n" if sources and old and not old.endswith(b"\n") else b""
        journal = old + gap + journal_text(place, *sources, run_id=run_id).encode()
    assert stored == journal
    assert {path: after.get(path) for path in expected} == expected
    assert set(after) - set(expected) <= folders


def assert_nothing_ran(outcome: Outcome, code: int = 1, text: str = "") -> None:
    assert (outcome.code, outcome.out) == (code, "")
    assert len(outcome.err.splitlines()) == 1
    assert text in outcome.err


def counts(applied: int, nothing: int, by_hand: int) -> str:
    return f"applied {applied}, nothing to do {nothing}, by hand {by_hand}"


def watch_renames(monkeypatch, before=lambda source: None) -> list:
    """Record each move; `before` runs ahead of it and can raise."""
    calls = []
    real = os.rename

    def rename(source, destination):
        calls.append((str(source), str(destination)))
        before(str(source))
        real(source, destination)

    monkeypatch.setattr(os, "rename", rename)
    return calls


def fail_at(target: object, error: BaseException):
    def before(source):
        if source == str(target):
            raise error
    return before


def call_main(capsys, *argv: object) -> Outcome:
    try:
        code = main([str(item) for item in argv])
    except SystemExit as stop:
        code = stop.code
    captured = capsys.readouterr()
    return Outcome(code, captured.out, captured.err)


# --- moves ------------------------------------------------------------------


def test_three_moves_share_one_run_id_in_manifest_order(place, apply, banner):
    place.hook.chmod(0o750)
    write(place.skill / "scripts/run.sh", b"\x00\xff\n").chmod(0o755)
    (place.skill / "empty").mkdir()
    before = snapshot(place.root)

    outcome = apply(place.skill, banner, place.hook)

    assert (outcome.code, outcome.err) == (0, "")
    assert outcome.lines[0] == f"run id: {RUN_ID}"
    assert outcome.lines[-2:] == [NOT_CHECKED, counts(3, 0, 0)]
    assert "apply by hand:" not in outcome.lines
    assert_moved(place, before, place.skill, banner, place.hook)
    assert place.journal.read_bytes() == (
        journal_text(place, place.skill, banner, place.hook).encode())
    assert stat.S_IMODE(place.journal.stat().st_mode) == 0o600


def test_run_id_and_trash_day_are_the_given_time_in_utc(place, apply):
    before = snapshot(place.root)

    outcome = apply(place.hook, now=LATER)

    assert outcome.lines[0] == f"run id: {LATER_ID}"
    assert_moved(place, before, place.hook, run_id=LATER_ID)
    assert place.journal.read_bytes() == (
        journal_text(place, place.hook, run_id=LATER_ID).encode())


def test_plan_predicts_the_output_of_the_apply(place, plan, apply, banner):
    grant = Action("add-permission", {"file": str(place.root / LOCATIONS[0]),
                                      "allow": "Bash(ls:*)"}, "T2")
    unsafe = write(place.config / "hooks/a$(x).py")
    folder = write(place.config / "hooks/old_folder/part.py").parent
    plugin = place.config / "skills/old_plugin"
    write(plugin / "SKILL.md", skill_text("old_plugin"))
    write(plugin / ".claude-plugin/plugin.json", "{}\n")
    items = (place.hook, place.config / "hooks/live_check.py", place.hook, grant, unsafe,
             place.config / "agents/helper.md", folder, plugin, place.skill, banner)
    before = snapshot(place.root)
    planned = plan(*items)

    outcome = apply(*items)

    assert (planned.code, outcome.code, outcome.err) == (0, 0, "")
    assert planned.lines[-1] == "would apply 3, nothing to do 1, by hand 6"
    assert outcome.lines == [f"run id: {RUN_ID}", *planned.lines[:-1], counts(3, 1, 6)]
    assert_moved(place, before, place.hook, place.skill, banner)
    assert place.journal.read_bytes() == (
        journal_text(place, place.hook, place.skill, banner).encode())


def test_skill_with_hooks_in_its_frontmatter_stays_as_planned(place, plan, apply):
    write(place.skill / "SKILL.md", skill_text("deep_search", "hooks:\n  Stop: []\n"))
    before = snapshot(place.root)
    planned = plan(place.skill)

    outcome = apply(place.skill)

    assert planned.lines[-1] == "would apply 0, nothing to do 0, by hand 1"
    assert (outcome.code, outcome.err) == (0, "")
    assert outcome.lines == [f"run id: {RUN_ID}", *planned.lines[:-1], counts(0, 0, 1)]
    assert_moved(place, before)


def test_run_without_actions_moves_nothing(place, apply):
    before = snapshot(place.root)

    outcome = apply()

    assert (outcome.code, outcome.err) == (0, "")
    assert outcome.lines == [f"run id: {RUN_ID}", NOT_CHECKED, counts(0, 0, 0)]
    assert_moved(place, before)


def test_second_apply_of_the_same_actions_has_nothing_to_do(place, apply):
    apply(place.hook, place.skill)
    before = snapshot(place.root)

    outcome = apply(place.hook, place.skill, now=LATER)

    assert (outcome.code, outcome.err) == (0, "")
    assert outcome.lines[-1] == counts(0, 2, 0)
    assert snapshot(place.root) == before


@pytest.mark.parametrize("name, elsewhere", [
    pytest.param("hooks/old_link.py", "dotfiles/tool.py", id="file"),
    pytest.param("skills/old_link", "dotfiles/tool", id="folder"),
])
def test_relative_link_is_moved_as_a_link(place, apply, name, elsewhere):
    write(place.root / "dotfiles/tool.py")
    write(place.root / "dotfiles/tool/SKILL.md", skill_text("old_link"))
    source = link(place.config / name, f"../../../{elsewhere}")
    before = snapshot(place.root)

    outcome = apply(source)

    assert (outcome.code, outcome.lines[-1]) == (0, counts(1, 0, 0))
    assert os.readlink(trash_path(place.config, RUN_ID, str(source))) == f"../../../{elsewhere}"
    assert_moved(place, before, source)
    assert place.journal.read_bytes() == journal_text(place, source).encode()


def test_logs_and_tool_caches_do_not_stop_the_move(place, apply):
    write(place.config / "hooks/x.log", "ran retired_guard.py\n")
    write(place.config / "hooks/.ruff_cache/entry", "retired_guard.py\n")
    before = snapshot(place.root)

    assert apply(place.hook).lines[-1] == counts(1, 0, 0)
    assert_moved(place, before, place.hook)


def test_action_line_is_printed_before_its_move(place, plan, capsys, monkeypatch):
    items = [as_action(place.hook), as_action(place.skill)]
    first, second = plan(*items).lines[:2]
    printed = []
    watch_renames(monkeypatch, lambda source: printed.append(capsys.readouterr().out))

    run(items, place.config, place.project, NOW, True)

    assert printed == [f"run id: {RUN_ID}\n{first}\n", f"{second}\n"]


# --- by hand ----------------------------------------------------------------


def test_file_that_moved_earlier_in_the_run_needs_nothing_any_more(place, apply):
    loader = write(place.config / "hooks/old_banner.sh", "python3 retired_guard.py\n")
    before = snapshot(place.root)

    outcome = apply(loader, place.hook)

    assert (outcome.code, outcome.lines[-1]) == (0, counts(2, 0, 0))
    assert_moved(place, before, loader, place.hook)


def test_file_that_moves_later_in_the_run_still_needs_its_target(place, apply):
    loader = write(place.config / "hooks/old_banner.sh", "python3 retired_guard.py\n")
    before = snapshot(place.root)

    outcome = apply(place.hook, loader)

    assert (outcome.code, outcome.lines[-1]) == (0, counts(1, 0, 1))
    [(target, reason)] = outcome.by_hand()
    assert target == str(place.hook)
    assert "old_banner.sh" in reason
    assert_moved(place, before, loader)
    assert place.journal.read_bytes() == journal_text(place, loader).encode()


def test_checks_read_the_live_files_just_before_each_move(place, apply, monkeypatch):
    calls = watch_renames(monkeypatch, lambda source: write(
        place.config / "hooks/new_user.py", "load('deep_search')\n"))

    outcome = apply(place.hook, place.skill)

    assert (outcome.code, outcome.lines[-1]) == (0, counts(1, 0, 1))
    [(target, reason)] = outcome.by_hand()
    assert target == str(place.skill)
    assert "new_user.py" in reason
    assert [source for source, _ in calls] == [str(place.hook)]
    assert place.skill.is_dir()


@pytest.mark.parametrize("command", [
    pytest.param("python3 $HOME/.claude/hooks/*.py", id="wildcard"),
    pytest.param("python3 $SOME_FOLDER/tool.py", id="unknown variable"),
])
def test_unclear_live_command_leaves_every_file_in_place(place, apply, command):
    write(place.root / LOCATIONS[0], hook_settings(command))
    before = snapshot(place.root)

    outcome = apply(place.hook, place.skill)

    assert (outcome.code, outcome.lines[-1]) == (0, counts(0, 0, 2))
    assert [target for target, _ in outcome.by_hand()] == [str(place.hook), str(place.skill)]
    assert_moved(place, before)


def test_taken_trash_path_is_not_overwritten(place, apply):
    write(Path(trash_path(place.config, RUN_ID, str(place.hook))), "older\n")
    before = snapshot(place.root)

    outcome = apply(place.hook, place.skill)

    assert (outcome.code, outcome.lines[-1]) == (0, counts(1, 0, 1))
    assert [target for target, _ in outcome.by_hand()] == [str(place.hook)]
    assert_moved(place, before, place.skill)


def test_settings_entries_are_listed_and_only_the_file_is_moved(place, apply):
    settings = json.loads((place.root / LOCATIONS[0]).read_text())
    settings["permissions"] = {"allow": ["Bash(ls:*)"], "deny": ["Bash(rm:*)"]}
    file = str(write(place.root / LOCATIONS[0], json.dumps(settings)))
    allow, event = {"file": file, "allow": "Bash(ls:*)"}, {"file": file, "event": "PreToolUse"}
    items = (
        Action("remove-settings-entry", allow, "T1"),
        Action("remove-settings-entry", {"file": file, "deny": "Bash(rm:*)"}, "T2"),
        as_action(place.hook),
        Action("remove-settings-entry", event, "T3"),
        Action("add-permission", "Bash(git push:*)", "T4"),
        Action("enable-plugin", "tool@market", "T5"),
        Action("grant-scope", allow, "T6"))
    assert {item.action for item in items} == set(ACTIONS)
    before = snapshot(place.root)

    outcome = apply(*items)

    assert (outcome.code, outcome.err, outcome.lines[-1]) == (0, "", counts(1, 0, 6))
    assert [target for target, _ in outcome.by_hand()] == [
        allow, {"file": file}, event, "Bash(git push:*)", "tool@market", allow]
    assert_moved(place, before, place.hook)


# --- output that must stay safe ---------------------------------------------


@pytest.mark.parametrize("command", [
    pytest.param("python3 $HOME/.claude/hooks/retired_guard.py --token s3cr3t", id="names it"),
    pytest.param("s3cr3t $SOME_FOLDER/tool.py", id="unclear"),
    pytest.param(f'python3 "/s3cr3t{"a" * 300}"', id="long word"),
])
def test_no_output_holds_the_text_of_a_live_command(place, apply, command):
    write(place.root / LOCATIONS[0], hook_settings(command))
    before = snapshot(place.root)

    outcome = apply(place.hook)

    assert (outcome.code, outcome.lines[-1]) == (0, counts(0, 0, 1))
    assert [target for target, _ in outcome.by_hand()] == [str(place.hook)]
    assert "s3cr3t" not in outcome.out + outcome.err
    assert_moved(place, before)


def test_no_output_holds_the_command_of_a_settings_target(place, apply):
    file = str(place.root / LOCATIONS[0])
    target = {"file": file, "event": "Stop", "command": "run s3cr3t"}

    outcome = apply(Action("remove-settings-entry", target, "T1"), place.hook)

    assert outcome.lines[-1] == counts(1, 0, 1)
    assert [shown for shown, _ in outcome.by_hand()] == [{"file": file, "event": "Stop"}]
    assert "other fields not shown" in outcome.out
    assert "s3cr3t" not in outcome.out + outcome.err


def test_control_character_in_a_reason_is_printed_escaped(place, apply):
    write(place.config / "hooks/\x1b[31mred.py", "retired_guard\n")

    outcome = apply(place.hook)

    assert outcome.lines[-1] == counts(0, 0, 1)
    assert "\x1b" not in outcome.out + outcome.err
    assert "\\u001b[31mred.py" in outcome.out


# --- a failed step ----------------------------------------------------------


@pytest.mark.parametrize("error, text", [
    (PermissionError(errno.EACCES, "Permission denied", "/s3cr3t"),
     "PermissionError: Permission denied"),
    (OSError(errno.ENOSPC, "No space left on device"), "OSError: No space left on device"),
    (OSError("s3cr3t"), "OSError"),
], ids=["denied", "full", "no strerror"])
def test_denied_second_move_stops_the_run_without_a_retry(
        place, plan, apply, banner, monkeypatch, error, text):
    items = (place.config / "hooks/live_check.py", place.hook, place.skill, banner)
    planned = plan(*items).lines
    hand = planned.index("apply by hand:")
    before = snapshot(place.root)
    calls = watch_renames(monkeypatch, fail_at(place.skill, error))

    outcome = apply(*items)

    assert outcome.code == 1
    assert outcome.err == (
        f"error: blocked at trash-path {json.dumps(str(place.skill))}: {json.dumps(text)}\n")
    later = json.dumps(str(banner))
    assert outcome.lines == [
        f"run id: {RUN_ID}", *(line for line in planned[:hand] if later not in line),
        "not run:", f"- trash-path {later}", *planned[hand:-1], counts(1, 0, 1)]
    assert calls == [(str(source), trash_path(place.config, RUN_ID, str(source)))
                     for source in (place.hook, place.skill)]
    assert_moved(place, before, place.hook, tried=(place.skill,))
    assert place.journal.read_bytes() == journal_text(place, place.hook).encode()


def test_failed_last_step_lists_no_later_actions(place, apply, monkeypatch):
    watch_renames(monkeypatch, fail_at(place.skill, PermissionError(errno.EPERM, "Not permitted")))

    outcome = apply(place.hook, place.skill)

    assert (outcome.code, outcome.lines[-1]) == (1, counts(1, 0, 0))
    assert '"PermissionError: Not permitted"' in outcome.err
    assert "not run:" not in outcome.lines
    assert CAN_BE_MISSING not in outcome.lines


def test_each_later_action_is_listed_as_not_run(place, apply, banner, monkeypatch):
    file = str(place.root / LOCATIONS[0])
    watch_renames(monkeypatch, fail_at(place.hook, PermissionError(errno.EPERM, "Not permitted")))

    outcome = apply(
        place.hook, place.skill,
        Action("add-permission", {"file": file, "allow": "Bash(ls:*)"}, "T2"),
        Action("remove-settings-entry", {"file": file, "command": "s3cr3t"}, "T3"), banner)

    first = outcome.lines.index("not run:")
    assert outcome.lines[first + 1:] == [
        f"- trash-path {json.dumps(str(place.skill))}",
        f"- add-permission {json.dumps({'file': file, 'allow': 'Bash(ls:*)'})}",
        f"- remove-settings-entry {json.dumps({'file': file})}, other fields not shown",
        f"- trash-path {json.dumps(str(banner))}",
        NOT_CHECKED, counts(0, 0, 0)]


@not_as_root
def test_real_permission_denial_blocks_the_step(place, apply):
    write(place.journal, f"{OLD_ENTRY}\n")
    before = snapshot(place.root)
    mode = stat.S_IMODE(place.config.stat().st_mode)
    place.config.chmod(0o555)
    try:
        outcome = apply(place.hook, place.skill)
    finally:
        place.config.chmod(mode)

    assert (outcome.code, outcome.lines[-1]) == (1, counts(0, 0, 0))
    assert outcome.err == (f"error: blocked at trash-path {json.dumps(str(place.hook))}: "
                           '"PermissionError: Permission denied"\n')
    assert snapshot(place.root) == before


@pytest.mark.parametrize("lands", [False, True], ids=["source stays", "lands elsewhere"])
def test_move_that_did_not_happen_is_blocked_and_not_in_the_journal(
        place, apply, monkeypatch, lands):
    real = os.rename

    def rename(source, destination):
        if lands:
            real(source, str(place.root / "elsewhere"))

    monkeypatch.setattr(os, "rename", rename)

    outcome = apply(place.hook, place.skill)

    assert (outcome.code, outcome.lines[-1]) == (1, counts(0, 0, 0))
    assert outcome.err.startswith(
        f"error: blocked at trash-path {json.dumps(str(place.hook))}: ")
    assert len(outcome.err.splitlines()) == 1
    assert f"- trash-path {json.dumps(str(place.skill))}" in outcome.lines
    assert CAN_BE_MISSING not in outcome.lines
    assert place.journal.read_bytes() == b""
    assert place.skill.is_dir()


def _fail_write(monkeypatch, place: Place) -> None:
    real = os.write

    def fail(handle, data):
        if os.fsencode(str(place.skill)) in bytes(data):
            raise OSError(errno.EIO, "Input/output error")
        return real(handle, data)

    monkeypatch.setattr(os, "write", fail)


def _fail_sync(monkeypatch, place: Place) -> None:
    real = os.fsync

    def fail(handle):
        if str(place.skill) in place.journal.read_text():
            raise OSError(errno.EIO, "Input/output error")
        return real(handle)

    monkeypatch.setattr(os, "fsync", fail)


@pytest.mark.parametrize("fail, written", [(_fail_write, False), (_fail_sync, True)],
                         ids=["write", "sync"])
def test_journal_line_that_cannot_be_stored_is_printed_raw(
        place, apply, banner, monkeypatch, fail, written):
    before = snapshot(place.root)
    fail(monkeypatch, place)

    outcome = apply(place.hook, place.skill, banner)

    assert (outcome.code, outcome.lines[-1]) == (1, counts(1, 0, 0))
    assert outcome.err == (f"error: blocked at trash-path {json.dumps(str(place.skill))}: "
                           '"OSError: Input/output error"\n')
    first = outcome.lines.index(CAN_BE_MISSING)
    assert outcome.lines[first + 1:first + 4] == [
        journal_text(place, place.skill).rstrip("\n"),
        "not run:", f"- trash-path {json.dumps(str(banner))}"]
    stored = (place.hook, place.skill) if written else (place.hook,)
    assert_moved(place, before, place.hook, place.skill,
                 journal=journal_text(place, *stored).encode())


# --- command line -----------------------------------------------------------


def test_command_line_apply_uses_the_clock_and_the_given_folders(place, capsys):
    config = place.root / "séconde"
    write(config / "settings.json", "{}\n")
    source = write(config / "hooks/old_banner.sh", "echo old\n")
    write(place.root / "user/.claude/settings.json", hook_settings(f"bash {source}"))
    manifest = write(place.root / "manifest.json", manifest_text(source))
    argv = ("--apply", manifest, "--config-dir", config, "--project-dir")

    outcome = call_main(capsys, *argv, place.root / "user")
    assert (outcome.code, outcome.lines[-1:]) == (0, [counts(0, 0, 1)])
    assert source.exists()

    start = datetime.now(timezone.utc)
    outcome = call_main(capsys, *argv, place.project)
    assert (outcome.code, outcome.err, outcome.lines[-1]) == (0, "", counts(1, 0, 0))
    run_id = re.fullmatch(r"run id: (\S+)", outcome.lines[0]).group(1)
    ran = datetime.strptime(run_id, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
    assert start <= ran <= datetime.now(timezone.utc)
    destination = trash_path(config, run_id, str(source))
    assert Path(destination).read_text() == "echo old\n"
    assert (config / "checkup-undo-log.md").read_bytes() == (
        journal_line(run_id, str(source), destination) + "\n").encode("utf-8")
    assert not place.journal.exists()


@pytest.mark.parametrize("version, action", [(2, "trash-path"), (1, "trash")],
                         ids=["version", "action"])
def test_invalid_manifest_moves_nothing(place, capsys, version, action):
    content = json.loads(manifest_text(place.hook, Action(action, str(place.skill), "T2")))
    content["version"] = version
    manifest = write(place.root / "manifest.json", json.dumps(content))
    before = snapshot(place.root)

    outcome = call_main(capsys, "--apply", manifest, "--config-dir", place.config,
                        "--project-dir", place.project)

    assert_nothing_ran(outcome, code=2)
    assert snapshot(place.root) == before


@pytest.mark.parametrize("modes", [("--plan", "--apply"), ()], ids=["both", "neither"])
def test_command_line_needs_exactly_one_mode(place, capsys, modes):
    manifest = write(place.root / "manifest.json", manifest_text(place.hook))
    before = snapshot(place.root)

    outcome = call_main(capsys, *(item for mode in modes for item in (mode, manifest)),
                        "--config-dir", place.config, "--project-dir", place.project)

    assert (outcome.code, outcome.out) == (2, "")
    assert snapshot(place.root) == before
