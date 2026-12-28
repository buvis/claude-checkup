"""Tests for fix_findings --apply: the journal, its lock, settings files that lead inside.

A test name must not hold a stem of a fixture file: pytest puts the name into `tmp_path`.
"""

from __future__ import annotations

import errno
import fcntl
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

import fix_findings
from test_fix_findings_apply import (OLD_ENTRY, applier, assert_moved, assert_nothing_ran,
                                     counts, journal_text, watch_renames)
from test_fix_findings_checks import (LEADS_INSIDE, LOCATIONS, Outcome, Place, link,
                                      make_place, manifest_text, planner, snapshot, write)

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
