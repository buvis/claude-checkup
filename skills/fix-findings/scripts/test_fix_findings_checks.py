"""Tests for fix_findings --plan: target checks, output, journal and settings checks.

The helpers without a leading underscore are shared with test_fix_findings_needed.py.
A test name must not hold a stem of a fixture file: pytest puts the name into `tmp_path`.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import fix_findings
from fix_findings import Action, journal_line, run, trash_path

import tombstones

NOW = datetime(2026, 12, 28, 10, 11, 12, 345678, tzinfo=timezone.utc)
RUN_ID = "2026-12-28T10:11:12.345678Z"
EARLIER = "2026-11-02T08:00:00.000001Z"
LOCATIONS = ("home/.claude/settings.json", "home/.claude/settings.local.json",
             "project/.claude/settings.json", "project/.claude/settings.local.json")
NOT_CHECKED = (
    "not checked: other projects and other .claude folders, managed settings, plugins, "
    "MCP servers, scripts outside the hooks folders, other files of a skill, instruction "
    "files, built-in items of the same name, logs and caches, files that a script loads "
    "without naming them")
WRONG_PLACE = "not a hook file in hooks/ or a skill in skills/"
LEADS_INSIDE = "a settings file leads into a folder that this tool changes"

not_as_root = pytest.mark.skipif(os.geteuid() == 0, reason="root ignores permissions")


# --- shared helpers ---------------------------------------------------------


@dataclass(frozen=True)
class Place:
    """A home with a config dir, and a project; `hook` and `skill` can be moved."""

    root: Path
    config: Path
    project: Path

    @property
    def hook(self) -> Path:
        return self.config / "hooks/retired_guard.py"

    @property
    def skill(self) -> Path:
        return self.config / "skills/deep_search"

    @property
    def journal(self) -> Path:
        return self.config / "checkup-undo-log.md"


@dataclass(frozen=True)
class Outcome:
    code: object
    out: str
    err: str

    @property
    def lines(self) -> list[str]:
        return self.out.splitlines()

    def by_hand(self) -> list[tuple[object, str]]:
        """The shown target and the reason of each by-hand action."""
        if "apply by hand:" not in self.lines:
            return []
        first = self.lines.index("apply by hand:") + 1
        return [_split(line) for line in self.lines[first:self.lines.index(NOT_CHECKED)]]


def _split(line: str) -> tuple[object, str]:
    dash, _, rest = line.split(" ", 2)
    target, size = json.JSONDecoder().raw_decode(rest)
    tail = rest[size:]
    marker = ", other fields not shown"
    tail = tail[len(marker):] if tail.startswith(marker) else tail
    assert (dash, tail[:3]) == ("-", ': "')
    return target, json.loads(tail[2:])


def write(path: Path, content: object = "x = 1\n") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content if isinstance(content, bytes) else str(content).encode())
    return path


def link(path: Path, target: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or path.exists():
        path.unlink()
    path.symlink_to(str(target))
    return path


def skill_text(name: str, extra: str = "") -> str:
    return f"---\nname: {name}\ndescription: text\n{extra}---\n"


def hook_settings(*commands: object, event: str = "PreToolUse") -> str:
    """Settings text; a command is a text, or a dict with `command` and `args`."""
    entries = [{"type": "command", **(item if isinstance(item, dict) else {"command": item})}
               for item in commands]
    return json.dumps({"hooks": {event: [{"matcher": "Bash", "hooks": entries}]}})


def make_place(tmp_path: Path, monkeypatch) -> Place:
    root = tmp_path.resolve() / "root"
    place = Place(root, root / "home/.claude", root / "project")
    for name in ("retired_guard.py", "live_check.py", "lib/old_lib.py"):
        write(place.config / "hooks" / name)
    for name in ("deep_search", "other_tool"):
        write(place.config / "skills" / name / "SKILL.md", skill_text(name))
    write(place.config / "agents/helper.md", skill_text("helper"))
    write(place.config / "commands/ship.md", "Ship it.\n")
    write(place.project / ".claude/hooks/own_check.sh")
    for name in LOCATIONS:
        write(root / name, "{}\n")
    write(root / LOCATIONS[0], hook_settings("python3 $HOME/.claude/hooks/live_check.py --all"))
    write(root / LOCATIONS[2], hook_settings(
        "bash $CLAUDE_PROJECT_DIR/.claude/hooks/own_check.sh", event="Stop"))
    monkeypatch.setenv("HOME", str(root / "home"))
    for name in ("CLAUDE_CONFIG_DIR", "CLAUDE_PROJECT_DIR"):
        monkeypatch.delenv(name, raising=False)
    return place


def snapshot(root: Path) -> dict:
    """Each path below `root` with its mode, and its link text or its bytes."""
    found = {}
    for folder, folders, files in os.walk(root):
        for name in folders + files:
            path = os.path.join(folder, name)
            mode = os.lstat(path).st_mode
            found[path] = (mode, _content(path, mode))
    return found


def _content(path: str, mode: int) -> object:
    if stat.S_ISLNK(mode):
        return os.readlink(path)
    if stat.S_ISREG(mode) and os.access(path, os.R_OK):
        return Path(path).read_bytes()
    return None


def as_action(item: object) -> Action:
    return item if isinstance(item, Action) else Action("trash-path", str(item), "T1")


def planner(place: Place, capsys):
    """`run` with `execute=False`, which must leave the whole tree as it is."""
    def plan(*items, config=place.config, project=place.project, now=NOW) -> Outcome:
        before = snapshot(place.root)
        code = run([as_action(item) for item in items], config, project, now, False)
        captured = capsys.readouterr()
        assert snapshot(place.root) == before
        return Outcome(code, captured.out, captured.err)
    return plan


def manifest_text(*items: object) -> str:
    actions = [as_action(item) for item in items]
    return json.dumps({"version": 1, "actions": [
        {"action": action.action, "target": action.target,
         "source_finding": action.source_finding} for action in actions]})


def run_script(place: Place, manifest: Path) -> Outcome:
    """The script in its own process, so that a read that blocks ends the test."""
    before = snapshot(place.root)
    done = subprocess.run(
        [sys.executable, fix_findings.__file__, "--plan", str(manifest),
         "--config-dir", str(place.config), "--project-dir", str(place.project)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", timeout=30,
        cwd=str(place.root))
    assert snapshot(place.root) == before
    return Outcome(done.returncode, done.stdout, done.stderr)


def assert_would_apply(outcome: Outcome, count: int = 1, nothing: int = 0) -> None:
    assert outcome.by_hand() == []
    assert (outcome.code, outcome.err) == (0, "")
    assert outcome.lines[-2:] == [
        NOT_CHECKED, f"would apply {count}, nothing to do {nothing}, by hand 0"]


def assert_by_hand(outcome: Outcome, target: object, *texts: object) -> str:
    """The only action is by hand, and its reason holds each text."""
    assert (outcome.code, outcome.err) == (0, "")
    assert outcome.lines[-2:] == [NOT_CHECKED, "would apply 0, nothing to do 0, by hand 1"]
    [(shown, reason)] = outcome.by_hand()
    assert shown == str(target)
    for text in texts:
        assert str(text) in reason
    return reason


def assert_stopped(outcome: Outcome, code: int, text: str = "") -> None:
    assert outcome.code == code
    assert "would apply" not in outcome.out
    assert len(outcome.err.splitlines()) == 1
    assert text in outcome.err


# --- fixtures ---------------------------------------------------------------


@pytest.fixture
def place(tmp_path, monkeypatch):
    return make_place(tmp_path, monkeypatch)


@pytest.fixture
def plan(place, capsys):
    return planner(place, capsys)


@pytest.fixture
def manifest(place):
    return write(place.root / "manifest.json", manifest_text(place.hook))


# --- output -----------------------------------------------------------------


def test_plan_of_clear_moves_prints_each_action_and_the_count(place, plan):
    outcome = plan(place.hook, Action("trash-path", str(place.skill), "dead \u00e9\x1b[31m\n"))

    assert outcome == Outcome(0, "\n".join([
        f'narrowing trash-path "{place.hook}" ("T1")',
        f'narrowing trash-path "{place.skill}" ("dead \\u00e9\\u001b[31m\\n")',
        NOT_CHECKED,
        "would apply 2, nothing to do 0, by hand 0", ""]), "")


def test_plan_without_actions_prints_only_the_closing_lines(plan):
    outcome = plan()

    assert (outcome.code, outcome.err) == (0, "")
    assert outcome.lines == [NOT_CHECKED, "would apply 0, nothing to do 0, by hand 0"]


def test_mixed_manifest_lists_all_other_actions_by_hand_and_keeps_settings(place, plan):
    file = str(write(place.root / LOCATIONS[1], json.dumps(
        {"permissions": {"allow": ["Bash(old:*)"], "deny": ["Read(x)"]}})))
    outcome = plan(
        Action("remove-settings-entry", {"allow": "Bash(old:*)", "file": file}, "T1"),
        place.hook,
        Action("remove-settings-entry", {"event": "Stop", "file": file}, "T2"),
        Action("remove-settings-entry", {"file": file, "deny": "Read(x)"}, "T3"),
        Action("remove-settings-entry", {"command": "s3cr3t", "allow": "Read(y)", "event": 5,
                                         "file": file}, "T4"),
        Action("add-permission", "Bash(git:*)", "T5"),
        Action("enable-plugin", "pack@market", "T6"),
        Action("grant-scope", {"scope": "s3cr3t"}, "T7"))
    shown = json.dumps(file)

    assert outcome.lines[:9] == [
        f'narrowing remove-settings-entry {{"file": {shown}, "allow": "Bash(old:*)"}} ("T1")',
        f'narrowing trash-path "{place.hook}" ("T1")',
        f'widening remove-settings-entry {{"file": {shown}, "event": "Stop"}} ("T2")',
        f'widening remove-settings-entry {{"file": {shown}}}, other fields not shown ("T3")',
        f'widening remove-settings-entry {{"file": {shown}, "allow": "Read(y)"}}'
        ', other fields not shown ("T4")',
        'widening add-permission "Bash(git:*)" ("T5")',
        'widening enable-plugin "pack@market" ("T6")',
        'widening grant-scope {}, other fields not shown ("T7")',
        "apply by hand:"]
    assert [line.split(" ")[1] for line in outcome.lines[9:-2]] == [
        "remove-settings-entry"] * 4 + ["add-permission", "enable-plugin", "grant-scope"]
    assert [target for target, _ in outcome.by_hand()] == [
        {"file": file, "allow": "Bash(old:*)"}, {"file": file, "event": "Stop"}, {"file": file},
        {"file": file, "allow": "Read(y)"}, "Bash(git:*)", "pack@market", {}]
    reasons = [reason for _, reason in outcome.by_hand()]
    assert "settings files are edited by hand" in reasons[0]
    assert all("not a narrowing action" in reason for reason in reasons[1:])
    assert outcome.lines[-2:] == [NOT_CHECKED, "would apply 1, nothing to do 0, by hand 7"]
    assert (outcome.code, outcome.err) == (0, "")
    assert "s3cr3t" not in outcome.out


def test_absent_target_is_nothing_to_do(place, plan):
    absent = [place.config / name for name in (
        "hooks/retired_guar", "hooks/retired_guard.pyc", "skills/deep")]

    assert_would_apply(plan(place.hook, *absent), count=1, nothing=3)


def test_repeat_of_a_move_is_nothing_to_do(place, plan):
    again = Action("trash-path", str(place.hook), "other finding")

    assert_would_apply(plan(place.hook, place.skill, again), count=2, nothing=1)


def test_repeat_of_a_by_hand_action_is_by_hand_again(place, plan):
    target = place.config / "agents/helper.md"

    outcome = plan(target, target)

    assert [shown for shown, _ in outcome.by_hand()] == [str(target)] * 2
    assert outcome.lines[-1] == "would apply 0, nothing to do 0, by hand 2"


# --- check 1: characters ----------------------------------------------------


@pytest.mark.parametrize("char", [
    "|", '"', "$", ">", "`", "\\", "\n", "\x1b", "\x7f", "\u200b",
    "\r", "\t", "\x01", "\x85", "\u2028"])
def test_name_with_an_unsafe_character_is_by_hand(place, plan, char):
    target = write(place.config / "hooks" / f"old{char}rule.py")
    outcome = plan(target)

    assert_by_hand(outcome, target, "unsafe character")
    assert "\x1b" not in outcome.out
    assert len(outcome.lines) == 5
    target.unlink()
    assert_by_hand(plan(target), target, "unsafe character")


def test_every_character_that_is_not_printable_is_unsafe(place, plan):
    # Not on disk: no file name can hold a null character.
    targets = [f"{place.config}/hooks/old{char}rule.py"
               for char in map(chr, range(0x2100)) if not char.isprintable()]
    assert f"{place.config}/hooks/old\0rule.py" in targets
    outcome = plan(*targets)

    assert (outcome.code, outcome.err) == (0, "")
    assert [target for target, _ in outcome.by_hand()] == targets
    assert all("unsafe character" in reason for _, reason in outcome.by_hand())


@pytest.mark.parametrize("name", ["old rule.py", "old'rule.py", "old&;<rule.py", "old+(1)=rule.py"])
def test_name_with_another_ascii_character_would_be_moved(place, plan, name):
    assert_would_apply(plan(write(place.config / "hooks" / name)))


# --- check 2: place and kind ------------------------------------------------


@pytest.mark.parametrize("target", [
    "{config}/agents/helper.md", "{config}/commands/ship.md", "{config}/settings.json",
    "{config}/plugins/retired_pack", "{config}/hooks", "{config}/skills", "{config}", "/",
    "{config}/hooks/lib/old_lib.py", "{config}/skills/deep_search/SKILL.md",
    "{project}/.claude/hooks/own_check.sh", "{config}-old/hooks/retired_guard.py",
    "{config}/hooks-old/retired_guard.py", "{config}/HOOKS/retired_guard.py",
    "hooks/retired_guard.py", "./hooks/retired_guard.py", "~/.claude/hooks/retired_guard.py",
    "{config}/hooks/.", "{config}/hooks/..", "{config}/hooks/",
    "{config}/hooks/retired_guard.py/", "{config}/hooks/./retired_guard.py",
    "{config}/hooks//retired_guard.py", "{config}/hooks/../hooks/retired_guard.py",
    "{config}/hooks/caf\u00e9_rule.py", "{config}/agents/gone.md",
])
def test_target_outside_the_two_folders_is_by_hand(place, plan, monkeypatch, target):
    monkeypatch.chdir(place.config)
    for name in ("plugins/retired_pack/hooks/x.py", "hooks/caf\u00e9_rule.py",
                 "hooks-old/retired_guard.py", "../.claude-old/hooks/retired_guard.py"):
        write(place.config / name)
    target = target.format(config=place.config, project=place.project)

    assert_would_apply(plan(place.hook))
    assert_by_hand(plan(target), target, WRONG_PLACE)


@pytest.mark.parametrize("folder", ["hooks", "skills"])
def test_target_in_a_linked_folder_is_by_hand(place, plan, folder):
    target = {"hooks": place.hook, "skills": place.skill}[folder]
    assert_would_apply(plan(target))
    (place.config / folder).rename(place.root / "store")
    link(place.config / folder, place.root / "store")

    assert_by_hand(plan(target), target, WRONG_PLACE)


@pytest.mark.parametrize("name", ["hooks/old_pack", "hooks/to_pack"])
def test_folder_in_hooks_is_by_hand(place, plan, name):
    write(place.root / "store/pack/x.py")
    write(place.config / "hooks/old_pack/x.py")
    link(place.config / "hooks/to_pack", place.root / "store/pack")

    assert_by_hand(plan(place.config / name), place.config / name, "not a plain")


def test_link_to_a_file_or_to_a_skill_would_be_moved(place, plan):
    write(place.root / "store/impl.py")
    write(place.root / "store/linked_tool/SKILL.md", skill_text("linked_tool"))
    hook = link(place.config / "hooks/linked_rule.py", "../../../store/impl.py")
    skill = link(place.config / "skills/linked_tool", place.root / "store/linked_tool")

    assert_would_apply(plan(hook, skill), count=2)


@pytest.mark.parametrize("name", ["hooks/broken.py", "skills/broken"])
def test_broken_link_as_target_is_by_hand(place, plan, name):
    target = link(place.config / name, "gone")

    assert_by_hand(plan(target), target, "not a ")


@pytest.mark.parametrize("text", [
    pytest.param("---\ndescription: d\n---\n", id="no name"),
    pytest.param("---\nname: 'deep_search'\nwebhooks: x\n---\nhooks: x\n", id="hooks in body"),
])
def test_skill_with_readable_frontmatter_would_be_moved(place, plan, text):
    write(place.skill / "SKILL.md", text)
    write(place.skill / ".claude-plugin-notes")

    assert_would_apply(plan(place.skill))


@pytest.mark.parametrize("text", [
    pytest.param("", id="empty"),
    pytest.param("# Deep search\n", id="no frontmatter"),
    pytest.param("---\nname: deep_search\n", id="open fence"),
    pytest.param("---\nname: {a: b}\n---\n", id="flow mapping"),
    pytest.param(skill_text("deep_search", "hooks:\n  Stop: []\n"), id="hooks key"),
    pytest.param(skill_text("deep_search_2"), id="longer name"),
    pytest.param(skill_text("search"), id="shorter name"),
])
def test_skill_with_other_frontmatter_is_by_hand(place, plan, text):
    assert_would_apply(plan(place.skill))
    write(place.skill / "SKILL.md", text)

    assert_by_hand(plan(place.skill), place.skill, "not a plain")


def test_skill_without_a_regular_definition_is_by_hand(place, plan):
    definition = place.skill / "SKILL.md"
    assert_would_apply(plan(place.skill))
    definition.rename(place.skill / "README.md")
    assert_by_hand(plan(place.skill), place.skill, "not a plain")
    definition.mkdir()
    assert_by_hand(plan(place.skill), place.skill, "not a plain")

    file = write(place.config / "skills/notes.md", skill_text("notes.md"))
    assert_by_hand(plan(file), file, "not a plain")


@pytest.mark.parametrize("make", [
    pytest.param(lambda path: path.mkdir(), id="folder"),
    pytest.param(write, id="file"),
    pytest.param(lambda path: link(path, "gone"), id="broken link"),
])
def test_skill_that_loads_as_a_plugin_is_by_hand(place, plan, make):
    assert_would_apply(plan(place.skill))
    make(place.skill / ".claude-plugin")

    assert_by_hand(plan(place.skill), place.skill, "not a plain")


# --- check 3: trash path ----------------------------------------------------


@pytest.mark.parametrize("make", [
    pytest.param(write, id="file"),
    pytest.param(lambda path: path.mkdir(), id="folder"),
    pytest.param(lambda path: link(path, "gone"), id="broken link"),
])
def test_taken_trash_path_is_by_hand(place, plan, make):
    trash = place.config / "_checkup_trash"
    for name in ("2026-12-28/hooks/retired_guard.pyc", "2026-12-28/skills/retired_guard.py",
                 "2026-12-27/hooks/retired_guard.py"):
        write(trash / name)
    assert_would_apply(plan(place.hook))
    make(trash / "2026-12-28/hooks/retired_guard.py")

    assert_by_hand(plan(place.hook), place.hook, "trash path")


@pytest.mark.parametrize("now, taken", [
    (datetime(2026, 12, 29, 1, 0, tzinfo=timezone(timedelta(hours=3))), True),
    (datetime(2026, 12, 27, 23, 0, tzinfo=timezone(timedelta(hours=-2))), True),
    (datetime(2026, 12, 28, 23, 0, tzinfo=timezone(timedelta(hours=-2))), False),
    (datetime(2026, 12, 28, 1, 0, tzinfo=timezone(timedelta(hours=3))), False),
])
def test_day_of_the_trash_folder_is_the_utc_day(place, plan, now, taken):
    write(place.config / "_checkup_trash/2026-12-28/hooks/retired_guard.py")
    outcome = plan(place.hook, now=now)

    if taken:
        assert_by_hand(outcome, place.hook, "trash path")
    else:
        assert_would_apply(outcome)


@pytest.mark.parametrize("position", [0, 1, 2])
def test_trash_path_that_the_journal_names_is_by_hand(place, plan, position):
    other = str(place.config / "hooks/retired_guard.pyc")
    lines = [journal_line(EARLIER, other, trash_path(place.config, RUN_ID, other)),
             journal_line(EARLIER, str(place.hook),
                          trash_path(place.config, EARLIER, str(place.hook)))]
    write(place.journal, "\n".join(lines) + "\n")
    assert_would_apply(plan(place.hook))

    lines.insert(position, journal_line(
        EARLIER, str(place.hook), trash_path(place.config, RUN_ID, str(place.hook))))
    write(place.journal, "\n".join(lines))
    assert_by_hand(plan(place.hook), place.hook, "trash path")


def test_trash_path_in_a_hand_written_journal_line_is_by_hand(place, plan):
    trashed = trash_path(place.config, RUN_ID, str(place.hook))
    line = "- 2026-12-28T10:00:00Z | trash | {} -> {} | undo: mv\n"
    write(place.journal, line.format(place.hook, f"{trashed}c"))
    assert_would_apply(plan(place.hook))
    write(place.journal, line.format(place.hook, trashed))

    assert_by_hand(plan(place.hook), place.hook, "trash path")


@pytest.mark.parametrize("name", [
    "_checkup_trash", "_checkup_trash/2026-12-28", "_checkup_trash/2026-12-28/hooks"])
@pytest.mark.parametrize("make", [
    pytest.param(write, id="file"),
    pytest.param(lambda path: link(path, "/"), id="link to a folder"),
    pytest.param(lambda path: link(path, "gone"), id="broken link"),
])
def test_trash_folder_that_is_no_real_folder_is_by_hand(place, plan, name, make):
    folder = place.config / name
    folder.mkdir(parents=True)
    assert_would_apply(plan(place.hook))
    folder.rmdir()
    make(folder)

    assert_by_hand(plan(place.hook), place.hook, "trash path")


# --- checks 4 and 5: settings files -----------------------------------------


@pytest.mark.parametrize("name", LOCATIONS)
@pytest.mark.parametrize("text", [
    pytest.param('{"hooks": ', id="broken JSON"),
    pytest.param("[]", id="list"),
    pytest.param('{"hooks": []}', id="list of events"),
    pytest.param('{"hooks": {"Stop": {}}}', id="event without a list"),
    pytest.param(hook_settings({"command": ["python3", "x.py"]}), id="command list"),
    pytest.param(hook_settings({"command": "true", "args": [5]}), id="number in args"),
])
def test_settings_file_that_is_not_understood_puts_moves_by_hand(place, plan, name, text):
    write(place.root / f"{name}.bak", text)
    assert_would_apply(plan(place.hook))
    write(place.root / name, text)

    assert_by_hand(plan(place.hook), place.hook, "cannot be read whole")
    assert_by_hand(plan(place.skill), place.skill, "cannot be read whole")


def test_absent_settings_files_do_not_stop_a_move(place, plan):
    for name in LOCATIONS:
        (place.root / name).unlink()

    assert_would_apply(plan(place.hook))


def test_settings_file_over_the_size_limit_puts_moves_by_hand(place, plan):
    settings = place.root / LOCATIONS[1]
    write(settings, "{}".ljust(tombstones.MAX_BYTES))
    assert_would_apply(plan(place.hook))
    write(settings, "{}".ljust(tombstones.MAX_BYTES + 1))

    assert_by_hand(plan(place.hook), place.hook, "cannot be read whole")


@not_as_root
def test_settings_file_without_read_permission_puts_moves_by_hand(place, plan):
    settings = place.root / LOCATIONS[2]
    assert_would_apply(plan(place.hook))
    settings.chmod(0)
    try:
        assert_by_hand(plan(place.hook), place.hook, "cannot be read whole")
    finally:
        settings.chmod(0o600)


@pytest.mark.parametrize("action, key", [
    ("remove-settings-entry", "allow"), ("remove-settings-entry", "event"),
    ("add-permission", "allow")])
@pytest.mark.parametrize("moves_first", [True, False])
def test_settings_entry_of_another_project_puts_moves_by_hand(
        place, plan, action, key, moves_first):
    def outcome(file):
        items = [place.hook, place.skill, Action(action, {"file": str(file), key: "Stop"}, "T2")]
        return plan(*(items if moves_first else reversed(items)))

    for name in LOCATIONS:
        assert outcome(place.root / name).lines[-1] == "would apply 2, nothing to do 0, by hand 1"
    for file in (place.root / "project2/.claude/settings.json",
                 place.root / "project/settings.json", place.root / f"{LOCATIONS[0]}.bak"):
        found = outcome(file)
        assert found.lines[-1] == "would apply 0, nothing to do 0, by hand 3"
        reasons = {target: reason for target, reason in found.by_hand()
                   if isinstance(target, str)}
        assert set(reasons) == {str(place.hook), str(place.skill)}
        assert all(f"run this from the project of {file}" in text for text in reasons.values())


# --- settings that lead inside ----------------------------------------------


@pytest.mark.parametrize("name", LOCATIONS)
@pytest.mark.parametrize("target", [
    "hooks/live_check.py", "checkup-undo-log.md", "skills/undone/settings.json",
    "_checkup_trash/2026-12-28/hooks/gone.json"])
def test_settings_link_into_a_changed_folder_stops_the_plan(place, plan, name, target):
    write(place.root / "dotfiles/settings.json", "{}")
    link(place.root / name, place.root / "dotfiles/settings.json")
    assert_would_apply(plan(place.hook))
    link(place.root / name, place.config / target)

    assert_stopped(plan(place.hook), 1, LEADS_INSIDE)


def test_skills_folder_as_a_link_to_the_config_dir_stops_the_plan(place, plan):
    assert_would_apply(plan(place.hook))
    (place.config / "skills").rename(place.root / "store")
    link(place.config / "skills", place.config)

    assert_stopped(plan(place.config / "skills/hooks"), 1, LEADS_INSIDE)


# --- journal check ----------------------------------------------------------


def _hard_link(path: Path, source: Path) -> None:
    path.unlink()
    os.link(str(source), str(path))


@pytest.mark.parametrize("make", [
    pytest.param(lambda path, place: link(path, place.root / "notes.md"), id="link"),
    pytest.param(lambda path, place: link(path, "gone.md"), id="broken link"),
    pytest.param(lambda path, place: _hard_link(path, place.root / LOCATIONS[1]), id="hard link"),
    pytest.param(lambda path, place: (path.unlink(), path.mkdir()), id="folder"),
])
def test_journal_that_is_no_plain_file_stops_the_plan(place, plan, make):
    write(place.root / "notes.md", "# Journal\n")
    write(place.journal, "# Journal\n")
    assert_would_apply(plan(place.hook))
    make(place.journal, place)

    assert_stopped(plan(place.hook), 1)


def _fill(journal: Path, size: int, last: bytes) -> None:
    line = b"#" * 79 + b"\n"
    write(journal, (line * (size // len(line) + 1))[:size - 1] + last)
    assert journal.stat().st_size == size


def _room(place: Place, *targets: Path) -> int:
    """The largest journal, with a last newline, that leaves room for the lines."""
    return tombstones.MAX_BYTES - sum(
        len(journal_line(RUN_ID, str(target), trash_path(place.config, RUN_ID, str(target)))) + 1
        for target in targets)


@pytest.mark.parametrize("last, missing", [
    pytest.param(b"\n", 0, id="last newline"), pytest.param(b"#", 1, id="no last newline")])
def test_journal_without_room_for_the_lines_stops_the_plan(place, plan, last, missing):
    others = [place.config / "agents/helper.md", Action("grant-scope", "all", "T2")]
    room = _room(place, place.hook) - missing
    _fill(place.journal, room, last)
    assert plan(place.hook, *others).lines[-1] == "would apply 1, nothing to do 0, by hand 2"
    assert_stopped(plan(place.hook, place.skill), 1)

    _fill(place.journal, room + 1, last)
    assert_stopped(plan(place.hook, *others), 1)

    _fill(place.journal, _room(place, place.hook, place.skill) - missing, last)
    assert_would_apply(plan(place.hook, place.skill), count=2)


def test_empty_journal_is_usable(place, plan):
    write(place.journal, "")

    assert_would_apply(plan(place.hook))


# --- the script in its own process ------------------------------------------


def test_script_prints_the_same_plan_as_the_function(place, plan, manifest):
    items = (place.hook, place.config / "agents/helper.md")
    write(manifest, manifest_text(*items))

    assert run_script(place, manifest) == plan(*items)


def test_pipe_in_place_of_a_file_does_not_block(place, manifest):
    assert_would_apply(run_script(place, manifest))
    os.mkfifo(str(place.journal))
    assert_stopped(run_script(place, manifest), 1)
    place.journal.unlink()

    settings = place.root / LOCATIONS[3]
    settings.unlink()
    os.mkfifo(str(settings))
    assert_by_hand(run_script(place, manifest), place.hook, "cannot be read whole")
    settings.unlink()

    place.hook.unlink()
    os.mkfifo(str(place.hook))
    assert_by_hand(run_script(place, manifest), place.hook, "not a ")

    os.mkfifo(str(place.root / "pipe.json"))
    assert_stopped(run_script(place, place.root / "pipe.json"), 2)
