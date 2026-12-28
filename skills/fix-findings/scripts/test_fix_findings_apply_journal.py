"""Tests for fix_findings --apply: the journal, its lock, settings files that lead inside.

A test name must not hold a stem of a fixture file: pytest puts the name into `tmp_path`.
"""

from __future__ import annotations

import errno
import fcntl
import json
import os
import stat
import subprocess
import sys
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest

import fix_findings
from test_fix_findings_apply import (CAN_BE_MISSING, OLD_ENTRY, applier, assert_moved,
                                     assert_nothing_ran, call_main, counts, journal_text,
                                     watch_renames)
from test_fix_findings_checks import (LEADS_INSIDE, LOCATIONS, NOW, RUN_ID, Outcome, Place,
                                      link, make_place, manifest_text, planner, snapshot,
                                      write)

import tombstones

FLOCK = fcntl.flock


# --- helpers ----------------------------------------------------------------


@pytest.fixture
def place(tmp_path, monkeypatch):
    return make_place(tmp_path, monkeypatch)


@pytest.fixture
def plan(place, capsys):
    return planner(place, capsys)


@pytest.fixture
def apply(place, capsys):
    return applier(place, capsys)


def fill(place: Place, size: int, last: bytes = b"\n") -> None:
    write(place.journal, b"x" * (size - 1) + last)


def before_the_lock(monkeypatch, change) -> None:
    """`change` runs once, after the journal is open and before it is locked."""
    waiting = [change]

    def flock(handle, operation):
        if waiting:
            waiting.pop()()
        return FLOCK(handle, operation)

    monkeypatch.setattr(fcntl, "flock", flock)


def is_locked(path: Path) -> bool:
    handle = os.open(str(path), os.O_RDWR)
    try:
        FLOCK(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(handle)
    return False


def apply_script(place: Place, manifest: Path) -> Outcome:
    """The script in its own process, so that a call that blocks ends the test."""
    done = subprocess.run(
        [sys.executable, fix_findings.__file__, "--apply", str(manifest),
         "--config-dir", str(place.config), "--project-dir", str(place.project)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", timeout=30,
        cwd=str(place.root))
    return Outcome(done.returncode, done.stdout, done.stderr)


# --- journal ----------------------------------------------------------------


@pytest.mark.parametrize("old, gap", [
    (b"", b""), (f"{OLD_ENTRY}\n".encode(), b""),
    (f"# Undo journal\n\n{OLD_ENTRY}".encode(), b"\n"), (b"- caf\xe9 \xff\r\n", b""),
], ids=["empty", "last newline", "no last newline", "not UTF-8"])
def test_new_lines_come_after_the_old_bytes(place, apply, old, gap):
    write(place.journal, old).chmod(0o640)

    outcome = apply(place.hook, place.skill)

    assert (outcome.code, outcome.err) == (0, "")
    assert place.journal.read_bytes() == (
        old + gap + journal_text(place, place.hook, place.skill).encode())
    assert stat.S_IMODE(place.journal.stat().st_mode) == 0o640


def test_each_line_is_in_the_journal_and_synced_before_the_next_move(
        place, apply, monkeypatch):
    events = []
    real = os.fsync

    def fsync(handle):
        assert os.fstat(handle).st_ino == place.journal.stat().st_ino
        events.append(("sync", place.journal.read_bytes()))
        real(handle)

    watch_renames(monkeypatch, lambda source: events.append(("move", source)))
    monkeypatch.setattr(os, "fsync", fsync)

    apply(place.hook, place.skill)

    assert events == [
        ("move", str(place.hook)), ("sync", journal_text(place, place.hook).encode()),
        ("move", str(place.skill)),
        ("sync", journal_text(place, place.hook, place.skill).encode())]


def test_short_writes_still_store_each_whole_line(place, apply, monkeypatch):
    write(place.journal, OLD_ENTRY)
    before = snapshot(place.root)
    real = os.write
    monkeypatch.setattr(os, "write", lambda handle, data: real(handle, bytes(data)[:10]))

    outcome = apply(place.hook, place.skill)

    assert (outcome.code, outcome.err, outcome.lines[-1]) == (0, "", counts(2, 0, 0))
    assert place.journal.read_bytes() == (
        f"{OLD_ENTRY}\n{journal_text(place, place.hook, place.skill)}".encode())
    assert_moved(place, before, place.hook, place.skill)


def _journal_is_a_link(place: Place) -> None:
    link(place.journal, write(place.root / "elsewhere.md", ""))


def _journal_is_a_broken_link(place: Place) -> None:
    link(place.journal, place.root / "gone.md")


def _journal_is_a_settings_file(place: Place) -> None:
    os.link(str(place.root / LOCATIONS[0]), str(place.journal))


def _journal_is_a_folder(place: Place) -> None:
    place.journal.mkdir()


@pytest.mark.parametrize("build", [
    _journal_is_a_link, _journal_is_a_broken_link, _journal_is_a_settings_file,
    _journal_is_a_folder,
], ids=["link", "broken link", "hard link", "folder"])
def test_unusable_journal_stops_plan_and_apply(place, plan, apply, build):
    build(place)
    before = snapshot(place.root)

    planned = plan(place.hook)
    assert planned.code == 1
    assert "would apply" not in planned.out

    assert_nothing_ran(apply(place.hook))
    assert snapshot(place.root) == before


def test_pipe_as_journal_stops_the_apply_without_a_wait(place):
    manifest = write(place.root / "manifest.json", manifest_text(place.hook))
    os.mkfifo(str(place.journal))
    before = snapshot(place.root)

    assert_nothing_ran(apply_script(place, manifest))
    assert snapshot(place.root) == before


@pytest.mark.parametrize("last, gap", [(b"\n", 0), (b"x", 1)],
                         ids=["last newline", "no last newline"])
def test_journal_can_grow_to_the_read_limit_and_no_further(place, plan, apply, last, gap):
    size = tombstones.MAX_BYTES - len(journal_text(place, place.hook)) - gap
    fill(place, size + 1, last)
    before = snapshot(place.root)

    assert plan(place.hook).code == 1
    assert_nothing_ran(apply(place.hook))
    assert snapshot(place.root) == before

    fill(place, size, last)
    assert plan(place.hook).code == 0
    assert apply(place.hook).lines[-1] == counts(1, 0, 0)
    assert place.journal.stat().st_size == tombstones.MAX_BYTES


def test_journal_needs_space_for_each_target_with_a_valid_path(place, plan, apply):
    fill(place, tombstones.MAX_BYTES - len(journal_text(place, place.hook)))
    used = place.config / "hooks/live_check.py"

    assert plan(place.hook, used).code == 1
    assert_nothing_ran(apply(place.hook, used))
    assert place.hook.exists()

    outcome = apply(place.hook, place.config / "agents/helper.md")
    assert (outcome.code, outcome.lines[-1]) == (0, counts(1, 0, 1))


# --- lock -------------------------------------------------------------------


def test_held_lock_stops_the_apply_without_a_wait(place):
    manifest = write(place.root / "manifest.json", manifest_text(place.hook))
    write(place.journal, f"{OLD_ENTRY}\n")
    before = snapshot(place.root)

    with open(place.journal, "rb") as other:
        FLOCK(other, fcntl.LOCK_EX)
        assert_nothing_ran(apply_script(place, manifest))
    assert snapshot(place.root) == before

    assert apply_script(place, manifest).lines[-1:] == [counts(1, 0, 0)]


@pytest.mark.parametrize("error", [None, PermissionError(errno.EPERM, "Not permitted")],
                         ids=["good run", "failed step"])
def test_lock_is_held_for_the_whole_run_and_free_after_it(place, apply, monkeypatch, error):
    held = []
    real = os.fsync

    def before_move(source):
        held.append(is_locked(place.journal))
        if error and source == str(place.skill):
            raise error

    def fsync(handle):
        real(handle)
        held.append(is_locked(place.journal))

    watch_renames(monkeypatch, before_move)
    monkeypatch.setattr(os, "fsync", fsync)

    assert apply(place.hook, place.skill).code == (1 if error else 0)

    assert held == [True] * (3 if error else 4)
    assert is_locked(place.journal) is False


@pytest.mark.parametrize("over", [0, 1], ids=["fits", "too large"])
def test_journal_that_another_run_filled_before_the_lock(place, apply, monkeypatch, over):
    size = tombstones.MAX_BYTES - len(journal_text(place, place.hook)) + over
    before = snapshot(place.root)
    before_the_lock(monkeypatch, lambda: fill(place, size))
    filled = b"x" * (size - 1) + b"\n"

    outcome = apply(place.hook)

    if over:
        assert_nothing_ran(outcome)
        assert_moved(place, before, journal=filled)
    else:
        assert (outcome.code, outcome.lines[-1]) == (0, counts(1, 0, 0))
        assert_moved(place, before, place.hook,
                     journal=filled + journal_text(place, place.hook).encode())


def test_journal_that_got_a_second_hard_link_before_the_lock(place, apply, monkeypatch):
    before_the_lock(monkeypatch, lambda: os.link(
        str(place.journal), str(place.root / "second.md")))

    assert_nothing_ran(apply(place.hook))
    assert place.hook.exists()
    assert place.journal.read_bytes() == b""


def _replace_the_journal(place: Place) -> None:
    os.replace(write(place.root / "new.md", f"{OLD_ENTRY}\n"), place.journal)


def _delete_the_journal(place: Place) -> None:
    place.journal.unlink()


@pytest.mark.parametrize("change", [_replace_the_journal, _delete_the_journal],
                         ids=["replaced", "deleted"])
def test_journal_that_lost_its_name_before_the_lock_stops_the_apply(
        place, apply, monkeypatch, change):
    write(place.journal, f"{OLD_ENTRY}\n")
    changed = {}

    def change_and_look():
        change(place)
        changed.update(snapshot(place.root))

    before_the_lock(monkeypatch, change_and_look)

    assert_nothing_ran(apply(place.hook))
    assert snapshot(place.root) == changed


@pytest.mark.parametrize("last", ["\n", ""], ids=["last newline", "no last newline"])
def test_trash_path_that_another_run_named_before_the_lock_is_by_hand(
        place, apply, monkeypatch, last):
    other = journal_text(place, place.hook).rstrip("\n") + last
    before = snapshot(place.root)
    before_the_lock(monkeypatch, lambda: write(place.journal, other))

    outcome = apply(place.hook, place.skill)

    assert (outcome.code, outcome.lines[-1]) == (0, counts(1, 0, 1))
    assert [target for target, _ in outcome.by_hand()] == [str(place.hook)]
    assert_moved(place, before, place.skill,
                 journal=journal_text(place, place.hook, place.skill).encode())


# --- settings files that lead inside ----------------------------------------


@pytest.mark.parametrize("name", LOCATIONS[::3], ids=["config", "project"])
@pytest.mark.parametrize("target", [
    "hooks/live_check.py", "checkup-undo-log.md",
    "_checkup_trash/2026-12-28/hooks/retired_guard.py", "skills/gone/settings.json",
], ids=["hook", "journal", "trash", "skill"])
def test_settings_link_into_a_changed_folder_stops_the_apply(place, apply, name, target):
    write(place.journal, "")
    link(place.root / name, place.config / target)
    before = snapshot(place.root)

    assert_nothing_ran(apply(place.hook), text=LEADS_INSIDE)
    assert snapshot(place.root) == before


def test_settings_link_into_a_dotfiles_repo_is_fine(place, apply):
    link(place.root / LOCATIONS[0], write(place.root / "dotfiles/hooks/settings.json", "{}\n"))
    before = snapshot(place.root)

    assert apply(place.hook).lines[-1] == counts(1, 0, 0)
    assert_moved(place, before, place.hook)


# --- one config dir, two spellings ------------------------------------------


@pytest.mark.parametrize("link_first", [True, False], ids=["link first", "real first"])
def test_trash_path_used_through_another_spelling_is_by_hand(place, capsys, link_first):
    other = replace(place, config=link(place.root / "alias", place.config))
    first, second = (other, place) if link_first else (place, other)
    later_id = "2026-12-28T11:11:12.345678Z"
    undo = ("--undo", RUN_ID, "--config-dir", first.config, "--project-dir", place.project)
    assert applier(first, capsys)(first.hook).lines[-1] == counts(1, 0, 0)
    assert call_main(capsys, *undo).code == 0

    outcome = applier(second, capsys)(second.hook, second.skill, now=NOW + timedelta(hours=1))

    assert (outcome.code, outcome.lines[-1]) == (0, counts(1, 0, 1))
    [(target, reason)] = outcome.by_hand()
    assert target == str(second.hook)
    assert "trash path" in reason
    stored = place.journal.read_text()
    assert stored.startswith(journal_text(first, first.hook))
    assert stored.endswith(journal_text(second, second.skill, run_id=later_id))
    call_main(capsys, *undo)
    assert place.hook.read_text() == "x = 1\n"
    assert not place.skill.exists()


# --- a line that is only partly written -------------------------------------


def write_only_part(monkeypatch, marker: Path) -> None:
    """The line that names `marker` is cut short, then the disk is full."""
    real = os.write
    cut = []

    def part(handle, data):
        if handle in cut:
            cut.remove(handle)
            raise OSError(errno.ENOSPC, "No space left on device")
        if os.fsencode(str(marker)) in bytes(data):
            cut.append(handle)
            return real(handle, bytes(data)[:40])
        return real(handle, data)

    monkeypatch.setattr(os, "write", part)


def watch_truncates(monkeypatch, place: Place, error: OSError | None = None) -> list:
    """For each truncate, record whether the journal is locked; `error` makes it fail."""
    held = []
    for name in ("ftruncate", "truncate"):
        def cut(target, length, real=getattr(os, name)):
            held.append(is_locked(place.journal))
            if error:
                raise error
            real(target, length)

        monkeypatch.setattr(os, name, cut)
    return held


@pytest.mark.parametrize("old, moved_first", [
    (b"", True), (OLD_ENTRY.encode(), False),
], ids=["after a stored line", "old end without newline"])
def test_part_of_a_line_is_taken_back_and_the_printed_line_restores(
        place, apply, capsys, monkeypatch, old, moved_first):
    write(place.journal, old)
    before = snapshot(place.root)
    earlier = (place.hook,) if moved_first else ()
    kept = old + journal_text(place, *earlier).encode()

    with monkeypatch.context() as patch:
        write_only_part(patch, place.skill)
        held = watch_truncates(patch, place)
        outcome = apply(*earlier, place.skill)

    assert (outcome.code, outcome.lines[-1]) == (1, counts(len(earlier), 0, 0))
    assert '"OSError: No space left on device"' in outcome.err
    assert place.journal.read_bytes() == kept
    assert held and all(held)
    line = outcome.lines[outcome.lines.index(CAN_BE_MISSING) + 1]
    assert line == journal_text(place, place.skill).rstrip("\n")

    gap = b"\n" if kept and not kept.endswith(b"\n") else b""
    with open(place.journal, "ab") as handle:
        handle.write(gap + line.encode() + b"\n")
    undone = call_main(capsys, "--undo", RUN_ID, "--config-dir", place.config,
                       "--project-dir", place.project)

    assert (undone.code, undone.lines[-1]) == (
        0, f"restored {len(earlier) + 1}, nothing to do 0, not restored 0")
    after = snapshot(place.root)
    before.pop(str(place.journal))
    assert {path: after.get(path) for path in before} == before


def test_fragment_that_cannot_be_taken_back_is_said(tmp_path, monkeypatch, capsys):
    outputs = []
    for name, error in (("a", None), ("b", OSError(errno.EPERM, "Not permitted"))):
        spot = make_place(tmp_path / name, monkeypatch)
        with monkeypatch.context() as patch:
            write_only_part(patch, spot.skill)
            watch_truncates(patch, spot, error)
            outcome = applier(spot, capsys)(spot.hook, spot.skill)

        assert (outcome.code, outcome.lines[-1]) == (1, counts(1, 0, 0))
        assert journal_text(spot, spot.skill).rstrip("\n") in outcome.lines
        whole = journal_text(spot, spot.hook).encode()
        stored = spot.journal.read_bytes()
        assert stored.startswith(whole)
        assert (len(stored) > len(whole)) is bool(error)
        text = (outcome.out + outcome.err).replace(str(spot.root), "<root>")
        outputs.append(text.splitlines())

    assert set(outputs[1]) - set(outputs[0])


# --- a failure after the move -----------------------------------------------


def fail_after_the_move(monkeypatch, place: Place, fault: str) -> None:
    """Once the skill has moved, `fault` happens before the script looks at the result."""
    source = str(place.skill)
    destination = fix_findings.trash_path(place.config, RUN_ID, source)
    broken = {"source": source, "destination": destination}.get(fault)
    moved = []
    rename, lstat = os.rename, os.lstat

    def move(old, new):
        rename(old, new)
        if str(old) == source:
            moved.append(True)
            if fault == "source is back":
                write(place.skill / "SKILL.md")

    def look(path, *args, **kwargs):
        if moved and str(path) == broken:
            moved.clear()  # once: the test's own snapshot looks at the tree too
            raise OSError(errno.EIO, "Input/output error")
        return lstat(path, *args, **kwargs)

    monkeypatch.setattr(os, "rename", move)
    monkeypatch.setattr(os, "lstat", look)


@pytest.mark.parametrize("fault", ["destination", "source", "source is back"])
def test_failure_after_the_move_is_blocked_and_prints_the_line(
        place, apply, monkeypatch, fault):
    banner = write(place.config / "hooks/old_banner.sh", "echo old\n")

    with monkeypatch.context() as patch:
        fail_after_the_move(patch, place, fault)
        outcome = apply(place.hook, place.skill, banner)

    assert (outcome.code, outcome.lines[-1]) == (1, counts(1, 0, 0))
    assert outcome.err.startswith(
        f"error: blocked at trash-path {json.dumps(str(place.skill))}: ")
    assert len(outcome.err.splitlines()) == 1
    assert ("Input/output error" in outcome.err) is (fault != "source is back")
    first = outcome.lines.index(CAN_BE_MISSING)
    assert outcome.lines[first + 1:first + 4] == [
        journal_text(place, place.skill).rstrip("\n"),
        "not run:", f"- trash-path {json.dumps(str(banner))}"]
    assert Path(fix_findings.trash_path(place.config, RUN_ID, str(place.skill))).is_dir()
    assert place.journal.read_text().startswith(journal_text(place, place.hook))
    assert banner.exists()


# --- project dir ------------------------------------------------------------


@pytest.mark.parametrize("mode", ["plan", "apply", "undo"])
@pytest.mark.parametrize("kind", ["absent", "broken link", "file"])
def test_project_dir_that_is_no_folder_is_wrong_usage(place, apply, capsys, kind, mode):
    bad = place.root / "elsewhere"
    if kind == "broken link":
        link(bad, "gone")
    elif kind == "file":
        write(bad)
    if mode == "undo":
        assert apply(place.hook).code == 0
        argv = ("--undo", RUN_ID, "--config-dir", place.config, "--project-dir")
    else:
        manifest = write(place.root / "manifest.json", manifest_text(place.hook))
        argv = (f"--{mode}", manifest, "--config-dir", place.config, "--project-dir")
    before = snapshot(place.root)

    outcome = call_main(capsys, *argv, bad)

    assert (outcome.code, outcome.out) == (2, "")
    assert outcome.err.strip()
    assert snapshot(place.root) == before
    assert call_main(capsys, *argv, place.project).code == 0


# --- modes of the trash folders ---------------------------------------------


def mode_of(path: Path) -> int:
    return stat.S_IMODE(os.lstat(path).st_mode)


@pytest.mark.parametrize("mask", [0o022, 0o000])
def test_each_new_trash_folder_is_private(place, apply, mask):
    trash = place.config / "_checkup_trash"
    old = os.umask(mask)
    try:
        outcome = apply(place.hook, place.skill)
    finally:
        os.umask(old)

    assert (outcome.code, outcome.lines[-1]) == (0, counts(2, 0, 0))
    day = trash / "2026-12-28"
    assert [mode_of(path) for path in (trash, day, day / "hooks", day / "skills")] == [0o700] * 4


def test_trash_folder_that_exists_keeps_its_mode(place, apply):
    trash = place.config / "_checkup_trash"
    day = trash / "2026-12-28"
    (day / "hooks").mkdir(parents=True)
    modes = {trash: 0o755, day: 0o750, day / "hooks": 0o775}
    for path, mode in modes.items():
        path.chmod(mode)
    before = snapshot(place.root)

    outcome = apply(place.hook, place.skill)

    assert (outcome.code, outcome.err, outcome.lines[-1]) == (0, "", counts(2, 0, 0))
    assert {path: mode_of(path) for path in modes} == modes
    assert mode_of(day / "skills") == 0o700
    assert_moved(place, before, place.hook, place.skill)
