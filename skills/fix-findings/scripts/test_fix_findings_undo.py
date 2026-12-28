"""Tests for fix_findings --undo: restore one run from the journal, and nothing else.

A test name must not hold a stem of a fixture file: pytest puts the name into `tmp_path`.
"""

from __future__ import annotations

import errno
import fcntl
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import fix_findings
from fix_findings import journal_line, trash_path
from test_fix_findings_apply import (applier, call_main, counts, fail_at, journal_text,
                                     watch_renames)
from test_fix_findings_apply_journal import before_the_lock, fill, is_locked
from test_fix_findings_checks import (EARLIER, LEADS_INSIDE, LOCATIONS, RUN_ID, Outcome, Place,
                                      link, make_place, manifest_text, not_as_root, snapshot,
                                      write)

import tombstones

SAME_DAY_ID = "2026-12-28T10:11:12.345679Z"
NOTHING = ": the source is present and the trash holds nothing"
FOREIGN = "not restored, not a line of this tool: "


# --- helpers ----------------------------------------------------------------


@pytest.fixture
def place(tmp_path, monkeypatch):
    return make_place(tmp_path, monkeypatch)


@pytest.fixture
def apply(place, capsys):
    return applier(place, capsys)


@pytest.fixture
def banner(place):
    return write(place.config / "hooks/old_banner.sh", "echo old\n")


@pytest.fixture
def undo(place, capsys):
    return undoer(place, capsys)


def undo_argv(place: Place, run_id: str = RUN_ID) -> list:
    return ["--undo", run_id, "--config-dir", place.config, "--project-dir", place.project]


def undoer(place: Place, capsys):
    """`--undo`, which must leave each settings file and the journal as they are."""
    def run_undo(run_id: str = RUN_ID) -> Outcome:
        kept = [str(place.root / name) for name in LOCATIONS] + [str(place.journal)]
        before = snapshot(place.root)
        outcome = call_main(capsys, *undo_argv(place, run_id))
        after = snapshot(place.root)
        assert [after.get(path) for path in kept] == [before.get(path) for path in kept]
        return outcome
    return run_undo


def undo_script(place: Place, **env: str) -> Outcome:
    """The script in its own process, so that a call that blocks ends the test."""
    done = subprocess.run(
        [sys.executable, fix_findings.__file__, *map(str, undo_argv(place))],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", timeout=30,
        cwd=str(place.root), env={**os.environ, **env})
    return Outcome(done.returncode, done.stdout, done.stderr)


def destination(place: Place, source: object) -> str:
    return trash_path(place.config, RUN_ID, str(source))


def line_of(place: Place, source: object) -> str:
    return journal_text(place, source).rstrip("\n")


def trashed(place: Place, *sources: object) -> None:
    """Move each source and write its journal line, as an apply does."""
    for source in sources:
        target = Path(destination(place, source))
        target.parent.mkdir(parents=True, exist_ok=True)
        os.rename(str(source), str(target))
    write(place.journal, journal_text(place, *sources))


def restored(source: object) -> str:
    return f"restored {json.dumps(str(source))}"


def nothing_to_do(source: object) -> str:
    return f"nothing to do {json.dumps(str(source))}{NOTHING}"


def reason_of(line: str, source: object) -> str:
    start = f"not restored {json.dumps(str(source))}: "
    assert line.startswith(start)
    return json.loads(line[len(start):])


def totals(done: int, nothing: int, failed: int) -> str:
    return f"restored {done}, nothing to do {nothing}, not restored {failed}"


def assert_refused(outcome: Outcome, code: int = 1, text: str = "") -> None:
    assert (outcome.code, outcome.out) == (code, "")
    assert len(outcome.err.splitlines()) == 1
    assert text in outcome.err


def outside_trash(place: Place) -> dict:
    """The tree without the journal and without the folders of the trash."""
    found = snapshot(place.root)
    found.pop(str(place.journal), None)
    trash = str(place.config / "_checkup_trash")
    return {path: value for path, value in found.items()
            if not (path.startswith(trash) and os.path.isdir(path)
                    and not os.path.islink(path))}


# --- restore ----------------------------------------------------------------


def test_restores_the_tree_in_reverse_order_and_a_second_run_changes_nothing(
        place, apply, undo, banner):
    place.hook.chmod(0o750)
    write(place.skill / "scripts/run.sh", b"\x00\xff\n").chmod(0o755)
    (place.skill / "empty").mkdir()
    before = outside_trash(place)
    assert apply(place.skill, banner, place.hook).lines[-1] == counts(3, 0, 0)

    first = undo()

    assert (first.code, first.err) == (0, "")
    assert first.lines == [restored(place.hook), restored(banner), restored(place.skill),
                           totals(3, 0, 0)]
    assert outside_trash(place) == before

    whole = snapshot(place.root)
    second = undo()

    assert (second.code, second.err) == (0, "")
    assert second.lines == [nothing_to_do(place.hook), nothing_to_do(banner),
                            nothing_to_do(place.skill), totals(0, 3, 0)]
    assert snapshot(place.root) == whole


def test_undo_function_uses_the_given_project_folder(place, apply, capsys):
    apply(place.hook)
    settings = place.root / LOCATIONS[2]
    old = settings.read_bytes()
    link(settings, place.config / "hooks/live_check.py")

    assert fix_findings.undo(RUN_ID, place.config, place.project) == 1
    assert LEADS_INSIDE in capsys.readouterr().err
    assert not place.hook.exists()

    settings.unlink()
    settings.write_bytes(old)
    assert fix_findings.undo(RUN_ID, place.config, place.project) == 0
    assert capsys.readouterr().out.splitlines() == [restored(place.hook), totals(1, 0, 0)]
    assert place.hook.read_bytes() == b"x = 1\n"


@pytest.mark.parametrize("target", ["live_check.py", "{config}/hooks/live_check.py", "gone.py"],
                         ids=["relative", "absolute", "dangling"])
def test_link_comes_back_with_its_link_text(place, undo, target):
    text = target.format(config=place.config)
    item = link(place.config / "hooks/alias.py", text)
    trashed(place, item)

    outcome = undo()

    assert (outcome.code, outcome.lines) == (0, [restored(item), totals(1, 0, 0)])
    assert os.readlink(str(item)) == text
    assert not os.path.lexists(destination(place, item))


def test_missing_parent_folder_of_the_source_is_made(place, apply, undo):
    apply(place.hook)
    shutil.rmtree(str(place.config / "hooks"))

    outcome = undo()

    assert (outcome.code, outcome.lines) == (0, [restored(place.hook), totals(1, 0, 0)])
    assert place.hook.read_bytes() == b"x = 1\n"


def test_names_that_share_a_beginning_are_both_restored(place, undo):
    short = write(place.config / "hooks/foo", "short\n")
    long = write(place.config / "hooks/foo.py", "long\n")
    trashed(place, short, long)

    outcome = undo()

    assert (outcome.code, outcome.lines) == (0, [restored(long), restored(short), totals(2, 0, 0)])
    assert (short.read_text(), long.read_text()) == ("short\n", "long\n")


def test_only_the_lines_of_the_given_run_are_restored_and_printed(place, undo):
    trashed(place, place.hook)
    other = trash_path(place.config, SAME_DAY_ID, str(place.skill))
    os.makedirs(os.path.dirname(other))
    os.rename(str(place.skill), other)
    with open(place.journal, "ab") as journal:
        journal.write((journal_line(SAME_DAY_ID, str(place.skill), other) + "\n").encode())

    outcome = undo()

    assert (outcome.code, outcome.lines) == (0, [restored(place.hook), totals(1, 0, 0)])
    assert not place.skill.exists()

    later = undo(SAME_DAY_ID)

    assert (later.code, later.lines) == (0, [restored(place.skill), totals(1, 0, 0)])


def test_journal_without_write_permission_can_be_undone(place, apply, undo):
    apply(place.hook)
    place.journal.chmod(0o400)

    assert undo().lines == [restored(place.hook), totals(1, 0, 0)]


def test_same_target_is_by_hand_for_an_apply_after_the_undo(place, apply, undo):
    apply(place.hook)
    undo()

    outcome = apply(place.hook)

    assert outcome.lines[-1] == counts(0, 0, 1)
    assert place.hook.exists()


def test_non_ascii_config_dir_is_read_as_utf8_in_an_ascii_locale(place):
    other = Place(place.root, place.root / "s\u00e9conde", place.project)
    item = write(other.config / "hooks/old.py", "old\n")
    trashed(other, item)

    outcome = undo_script(other, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")

    assert (outcome.code, outcome.err) == (0, "")
    assert outcome.lines == [restored(item), totals(1, 0, 0)]
    assert item.read_text() == "old\n"


# --- the table of states ----------------------------------------------------


def _source_is_back(place: Place) -> None:
    write(place.hook, "new\n")


def _source_is_a_dangling_link(place: Place) -> None:
    link(place.hook, place.root / "gone")


def _trash_is_emptied(place: Place) -> None:
    shutil.rmtree(str(place.config / "_checkup_trash"))


@pytest.mark.parametrize("change, words", [
    (_source_is_back, "both the source and the trash path are present"),
    (_source_is_a_dangling_link, "both the source and the trash path are present"),
    (_trash_is_emptied, "both the source and the trash path are absent"),
], ids=["present", "dangling source", "absent"])
def test_unclear_state_is_not_restored(place, apply, undo, change, words):
    apply(place.hook)
    change(place)
    before = snapshot(place.root)

    outcome = undo()

    assert (outcome.code, outcome.err) == (1, "")
    first, last = outcome.lines
    assert words in reason_of(first, place.hook)
    assert last == totals(0, 0, 1)
    assert snapshot(place.root) == before


@pytest.mark.parametrize("other", [
    f'- {EARLIER} | trash | "/x" -> "{{dest}}" | undo: mv',
    f"- {EARLIER} | trash | /x -> {{dest}} | undo: mv",
    'kept "{dest}" for later',
    f"- {EARLIER} | trash | /x -> {{upper}} | undo: mv",
    "{tool}",
], ids=["quoted", "not quoted", "quotes only", "other case", "other run"])
@pytest.mark.parametrize("first", [True, False], ids=["before", "after"])
def test_trash_path_that_another_line_names_is_not_restored(
        place, apply, undo, other, first):
    apply(place.hook, place.skill)
    dest = destination(place, place.hook)
    other = other.format(dest=dest, upper=dest.upper(),
                         tool=journal_line(EARLIER, str(place.hook), dest))
    old = place.journal.read_bytes()
    added = f"{other}\n".encode()
    place.journal.write_bytes(added + old if first else old + added)

    outcome = undo()

    assert (outcome.code, outcome.err) == (1, "")
    good, bad, last = outcome.lines
    assert good == restored(place.skill)
    reason = reason_of(bad, place.hook)
    assert reason.startswith("another line names this trash path: ")
    assert other in reason
    assert last == totals(1, 0, 1)
    assert not place.hook.exists()


def test_trash_path_that_another_line_spells_through_an_alias_is_not_restored(
        place, apply, undo):
    apply(place.hook)
    alias = link(place.root / "alias", place.config)
    spelled = destination(place, place.hook).replace(str(place.config), str(alias))
    other = f"- {EARLIER} | trash | /x -> {spelled} | undo: mv"
    with open(place.journal, "ab") as journal:
        journal.write(f"{other}\n".encode())
    before = snapshot(place.root)

    outcome = undo()

    bad, last = outcome.lines
    assert reason_of(bad, place.hook) == f"another line names this trash path: {other}"
    assert (outcome.code, last) == (1, totals(0, 0, 1))
    assert snapshot(place.root) == before


@pytest.mark.parametrize("suffix", [".bak", "/below", " 2"])
def test_line_with_a_similar_trash_path_does_not_block(place, apply, undo, suffix):
    apply(place.hook)
    near = destination(place, place.hook) + suffix
    with open(place.journal, "ab") as journal:
        journal.write(f"- {EARLIER} | trash | /x -> {near} | undo: mv\n".encode())

    assert undo().lines == [restored(place.hook), totals(1, 0, 0)]


def test_second_copy_of_a_line_counts_as_another_line(place, apply, undo):
    apply(place.hook)
    line = line_of(place, place.hook)
    place.journal.write_bytes(f"{line}\n{line}\n".encode())

    outcome = undo()

    assert (outcome.code, outcome.lines[-1]) == (1, totals(0, 0, 2))
    for printed in outcome.lines[:-1]:
        assert line in reason_of(printed, place.hook)
    assert not place.hook.exists()


def test_present_source_with_an_empty_trash_is_nothing_to_do_before_other_lines(
        place, apply, undo):
    apply(place.hook)
    undo()
    line = line_of(place, place.hook)
    place.journal.write_bytes(f"{line}\n{line}\n".encode())

    outcome = undo()

    assert (outcome.code, outcome.lines) == (
        0, [nothing_to_do(place.hook), nothing_to_do(place.hook), totals(0, 2, 0)])


@pytest.mark.parametrize("folder", [
    "_checkup_trash", "_checkup_trash/2026-12-28", "_checkup_trash/2026-12-28/hooks",
])
def test_link_in_place_of_a_trash_folder_is_not_restored(place, apply, undo, folder):
    apply(place.hook)
    linked = place.config / folder
    os.rename(str(linked), str(place.root / "elsewhere"))
    link(linked, place.root / "elsewhere")
    before = snapshot(place.root)

    outcome = undo()

    assert (outcome.code, outcome.err) == (1, "")
    assert str(linked) in reason_of(outcome.lines[0], place.hook)
    assert outcome.lines[1:] == [totals(0, 0, 1)]
    assert snapshot(place.root) == before


@pytest.mark.parametrize("kind", ["folder", "file"])
def test_linked_hooks_folder_keeps_its_item_in_the_trash(place, apply, undo, kind):
    apply(place.hook, place.skill)
    hooks = place.config / "hooks"
    target = place.root / "moved_hooks"
    os.rename(str(hooks), str(target))
    link(hooks, target if kind == "folder" else write(place.root / "plain"))

    outcome = undo()

    assert (outcome.code, outcome.err) == (1, "")
    assert outcome.lines[0] == restored(place.skill)
    assert outcome.lines[1].startswith("not restored")
    assert outcome.lines[2:] == [totals(1, 0, 1)]
    assert os.path.exists(destination(place, place.hook))
    assert not (target / place.hook.name).exists()


# --- failed steps -----------------------------------------------------------


@pytest.mark.parametrize("error, words", [
    (PermissionError(errno.EPERM, "Not permitted"), "PermissionError: Not permitted"),
    (OSError(errno.ENOSPC, "No space left"), "OSError: No space left"),
    (OSError("secret words"), "OSError"),
], ids=["denied", "full", "no strerror"])
def test_failed_move_is_reported_once_and_the_other_lines_still_run(
        place, apply, undo, banner, monkeypatch, error, words):
    apply(place.skill, banner, place.hook)
    moves = [(destination(place, item), str(item)) for item in (place.hook, banner, place.skill)]
    calls = watch_renames(monkeypatch, fail_at(moves[1][0], error))

    outcome = undo()

    assert calls == moves
    assert (outcome.code, outcome.err) == (1, "")
    first, failed, third, last = outcome.lines
    assert (first, third, last) == (restored(place.hook), restored(place.skill), totals(2, 0, 1))
    reason = reason_of(failed, banner)
    assert words in reason
    assert "Errno" not in reason and "secret" not in reason
    assert not banner.exists()


def test_move_that_does_nothing_is_not_reported_as_restored(place, apply, undo, monkeypatch):
    apply(place.hook)
    monkeypatch.setattr(os, "rename", lambda source, target: None)

    outcome = undo()

    assert (outcome.code, outcome.err) == (1, "")
    assert reason_of(outcome.lines[0], place.hook)
    assert outcome.lines[1:] == [totals(0, 0, 1)]


@not_as_root
def test_trash_folder_that_cannot_be_searched_fails_only_its_line(place, apply, undo):
    apply(place.hook, place.skill)
    folder = Path(destination(place, place.hook)).parent
    folder.chmod(0)
    try:
        outcome = undo()
    finally:
        folder.chmod(0o700)

    assert (outcome.code, outcome.err) == (1, "")
    assert outcome.lines[0] == restored(place.skill)
    assert "PermissionError" in reason_of(outcome.lines[1], place.hook)
    assert outcome.lines[2:] == [totals(1, 0, 1)]


# --- lines that an apply does not write -------------------------------------


def _exact(place: Place, source: str) -> tuple:
    """The line of an apply for any source, and the trash path that it names."""
    return line_of(place, source), destination(place, source)


def _changed(place: Place, old: str, new: str) -> tuple:
    return line_of(place, place.hook).replace(old, new, 1), destination(place, place.hook)


FORGED = {
    "other destination": lambda p: (
        journal_line(RUN_ID, str(p.hook), destination(p, p.config / "hooks/other.py")),
        destination(p, p.config / "hooks/other.py")),
    "other source": lambda p: _changed(p, str(p.hook), str(p.config / "hooks/else.py")),
    "changed command": lambda p: _changed(p, "mv -n", "touch mark && mv -n"),
    "extra text": lambda p: (line_of(p, p.hook) + " && touch mark", destination(p, p.hook)),
    "trailing space": lambda p: (line_of(p, p.hook) + " ", destination(p, p.hook)),
    "other folder": lambda p: _exact(p, f"{p.config}/agents/extra.md"),
    "outside the config": lambda p: _exact(p, f"{p.project}/hooks/extra.py"),
    "dot segments": lambda p: _exact(p, f"{p.config}/skills/../hooks/extra.py"),
    "substitution": lambda p: _exact(p, f"{p.config}/hooks/a$(touch mark).py"),
    "backtick": lambda p: _exact(p, f"{p.config}/hooks/a`touch mark`.py"),
    "not ASCII": lambda p: _exact(p, f"{p.config}/hooks/caf\u00e9.py"),
}


@pytest.mark.parametrize("forge", FORGED.values(), ids=list(FORGED))
def test_changed_line_is_printed_and_never_obeyed(place, apply, undo, monkeypatch, forge):
    apply(place.hook, place.skill)
    line, named = forge(place)
    if not os.path.exists(named):
        write(Path(named))
    skill_line = line_of(place, place.skill)
    place.journal.write_bytes(f"{skill_line}\n{line}\n".encode())
    monkeypatch.chdir(place.root)

    def forbidden(*args, **kwargs):
        raise AssertionError("a process was started")

    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(os, "system", forbidden)

    outcome = undo()

    assert (outcome.code, outcome.err) == (1, "")
    assert outcome.lines == [FOREIGN + json.dumps(line), restored(place.skill), totals(1, 0, 1)]
    assert os.path.exists(named)
    assert not place.hook.exists()
    assert not (place.root / "mark").exists()


def test_odd_bytes_do_not_stop_the_good_lines(place, apply, undo, banner):
    apply(place.hook, place.skill, banner)
    crlf = line_of(place, place.hook) + "\r"
    place.journal.write_bytes(b"".join([
        b"- caf\xe9 \xff\r\n", f"{line_of(place, banner)}\n".encode(), f"{crlf}\n".encode(),
        f"- {RUN_ID} | ".encode() + b"\xff\n", line_of(place, place.skill).encode()]))

    outcome = undo()

    assert (outcome.code, outcome.err) == (1, "")
    skill, binary, returned, last_item, last = outcome.lines
    assert (skill, last_item, last) == (restored(place.skill), restored(banner), totals(2, 0, 2))
    assert binary.startswith(FOREIGN)
    assert returned == FOREIGN + json.dumps(crlf)
    assert not place.hook.exists()


def test_only_a_newline_ends_a_journal_line(place, apply, undo, banner):
    apply(place.hook, place.skill, banner)
    place.journal.write_bytes((
        f"note\u2028{line_of(place, place.hook)}\n"
        f"note\r{line_of(place, place.skill)}\n"
        f"{line_of(place, banner)}\n").encode())

    outcome = undo()

    assert (outcome.code, outcome.lines) == (0, [restored(banner), totals(1, 0, 0)])
    assert not place.hook.exists()
    assert not place.skill.exists()


# --- nothing is tried -------------------------------------------------------


@pytest.mark.parametrize("run_id", [
    "", RUN_ID + "\n", RUN_ID[:-1], RUN_ID[:10], RUN_ID + "0", "x" + RUN_ID,
    RUN_ID.replace(".345678", ".34567"), RUN_ID.replace("2", "\u0662"),
], ids=["empty", "newline", "no Z", "day only", "longer", "text before", "short fraction",
        "other digits"])
def test_malformed_run_id_is_a_usage_error(place, apply, undo, run_id):
    apply(place.hook)
    before = snapshot(place.root)

    assert_refused(undo(run_id), code=2)
    assert snapshot(place.root) == before


@pytest.mark.parametrize("run_id", [SAME_DAY_ID, EARLIER])
def test_run_without_a_journal_line_is_refused(place, apply, undo, run_id):
    apply(place.hook)
    before = snapshot(place.root)

    assert_refused(undo(run_id))
    assert snapshot(place.root) == before


def test_missing_config_dir_is_exit_2_and_is_not_made(place, capsys):
    before = snapshot(place.root)

    outcome = call_main(capsys, "--undo", RUN_ID, "--config-dir", place.root / "no-config",
                        "--project-dir", place.project)

    assert_refused(outcome, code=2)
    assert snapshot(place.root) == before


@pytest.mark.parametrize("mode", ["--plan", "--apply"])
def test_undo_cannot_be_combined_with_another_mode(place, apply, undo, capsys, mode):
    apply(place.hook)
    manifest = write(place.root / "manifest.json", manifest_text(place.skill))
    before = snapshot(place.root)

    outcome = call_main(capsys, mode, manifest, *undo_argv(place))

    assert (outcome.code, outcome.out) == (2, "")
    assert snapshot(place.root) == before
    assert undo().lines == [restored(place.hook), totals(1, 0, 0)]


def _journal_is_absent(place: Place) -> None:
    place.journal.unlink()


def _journal_is_a_link(place: Place) -> None:
    os.rename(str(place.journal), str(place.root / "elsewhere.md"))
    link(place.journal, place.root / "elsewhere.md")


def _journal_is_a_broken_link(place: Place) -> None:
    link(place.journal, place.root / "gone.md")


def _journal_has_two_links(place: Place) -> None:
    os.link(str(place.journal), str(place.root / "second.md"))


def _journal_is_a_folder(place: Place) -> None:
    place.journal.unlink()
    place.journal.mkdir()


@pytest.mark.parametrize("change", [
    _journal_is_absent, _journal_is_a_link, _journal_is_a_broken_link, _journal_has_two_links,
    _journal_is_a_folder,
], ids=["absent", "link", "broken link", "hard link", "folder"])
def test_unusable_journal_restores_nothing(place, apply, undo, change):
    apply(place.hook)
    change(place)
    before = snapshot(place.root)

    assert_refused(undo())
    assert snapshot(place.root) == before


def test_pipe_as_journal_is_refused_without_a_wait(place):
    os.mkfifo(str(place.journal))
    before = snapshot(place.root)

    assert_refused(undo_script(place))
    assert snapshot(place.root) == before


def test_held_lock_is_refused_without_a_wait(place, apply):
    apply(place.hook)
    before = snapshot(place.root)

    with open(place.journal, "rb") as other:
        fcntl.flock(other, fcntl.LOCK_EX)
        assert_refused(undo_script(place))
    assert snapshot(place.root) == before

    assert undo_script(place).lines == [restored(place.hook), totals(1, 0, 0)]


def test_lock_is_held_during_each_move_and_free_after_the_run(
        place, apply, undo, monkeypatch):
    apply(place.hook, place.skill)
    held = []
    watch_renames(monkeypatch, lambda source: held.append(is_locked(place.journal)))

    assert undo().code == 0

    assert held == [True, True]
    assert is_locked(place.journal) is False


@pytest.mark.parametrize("change", [
    lambda place: fill(place, tombstones.MAX_BYTES + 1), _journal_has_two_links,
], ids=["too large", "hard link"])
def test_journal_is_checked_again_after_the_lock(place, apply, capsys, monkeypatch, change):
    apply(place.hook)
    before_the_lock(monkeypatch, lambda: change(place))

    assert_refused(call_main(capsys, *undo_argv(place)))
    assert not place.hook.exists()
    assert os.path.exists(destination(place, place.hook))


@pytest.mark.parametrize("end", [b"\n", b""], ids=["last newline", "no last newline"])
def test_journal_is_read_up_to_the_limit_and_not_beyond(place, apply, undo, end):
    apply(place.hook)
    tail = line_of(place, place.hook).encode() + end
    padding = b"x" * (tombstones.MAX_BYTES - len(tail) - 1)
    place.journal.write_bytes(padding + b"x\n" + tail)
    before = snapshot(place.root)

    refused = undo()

    assert_refused(refused, text="undo:")
    assert "by hand" in refused.err
    assert snapshot(place.root) == before

    place.journal.write_bytes(padding + b"\n" + tail)
    assert place.journal.stat().st_size == tombstones.MAX_BYTES
    assert undo().lines == [restored(place.hook), totals(1, 0, 0)]


@pytest.mark.parametrize("target", [
    "hooks/live_check.py", "checkup-undo-log.md", "_checkup_trash/gone/settings.json",
    "skills/deep_search/settings.json",
], ids=["hook", "journal", "trash", "skill that comes back"])
@pytest.mark.parametrize("name", LOCATIONS, ids=["user", "user local", "project", "local"])
def test_settings_link_into_a_changed_place_restores_nothing(
        place, apply, undo, name, target):
    apply(place.hook, place.skill)
    link(place.root / name, place.config / target)
    before = snapshot(place.root)

    assert_refused(undo(), text=LEADS_INSIDE)
    assert snapshot(place.root) == before


def test_settings_link_into_another_folder_is_fine(place, apply, undo):
    link(place.root / LOCATIONS[0], write(place.root / "dotfiles/hooks/settings.json", "{}\n"))
    apply(place.hook)

    assert undo().lines == [restored(place.hook), totals(1, 0, 0)]
