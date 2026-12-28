"""Tests for fix_findings --plan: what needs the target, and the command line."""

from __future__ import annotations

import errno
import json
import os
import re

import pytest

import fix_findings
from fix_findings import main
from test_fix_findings_checks import (LOCATIONS, WRONG_PLACE, Outcome, assert_by_hand,
                                      assert_stopped, assert_would_apply, hook_settings,
                                      link, make_place, manifest_text, not_as_root, planner,
                                      run_script, skill_text, snapshot, write)

import tombstones

UNCLEAR = "cannot tell what a command runs"
COMMAND = "a command needs it"
FILES = "other files need it"
SEARCH = "cannot search"
EVENTS = ("PostToolUse", "Stop", "SessionStart", "UserPromptSubmit")
SEARCHED = (
    "home/.claude/hooks/dispatch.py", "home/.claude/hooks/lib/deep/run",
    "home/.claude/agents/sub/probe.md", "home/.claude/commands/check.md",
    "home/.claude/skills/other_tool/SKILL.md", "project/.claude/hooks/run.sh",
    "project/.claude/agents/probe.md", "project/.claude/commands/sub/check.md",
    "project/.claude/skills/own_tool/SKILL.md",
    # Names that are close to one that the search leaves out.
    "home/.claude/hooks/run.log.py", "home/.claude/hooks/x_cache/run.py",
    "home/.claude/hooks/__pycache__2/run.py", "home/.claude/hooks/cache.json")


@pytest.fixture
def place(tmp_path, monkeypatch):
    return make_place(tmp_path, monkeypatch)


@pytest.fixture
def plan(place, capsys):
    return planner(place, capsys)


@pytest.fixture
def cli(place, capsys):
    """`main`, with the exit code of a usage error as its result."""
    def call(*argv) -> Outcome:
        before = snapshot(place.root)
        try:
            code = main([str(item) for item in argv])
        except SystemExit as stop:
            code = stop.code
        captured = capsys.readouterr()
        assert snapshot(place.root) == before
        return Outcome(code, captured.out, captured.err)
    return call


@pytest.fixture
def manifest(place):
    return write(place.root / "manifest.json", manifest_text(place.hook))


@pytest.fixture
def links(place):
    """Links that lead to the hook, above it, or to another hook."""
    write(place.project / "tools/present.sh")
    for name, target in {
            "bin/guard": place.hook, "project/launch": place.hook,
            "project/tools/start": place.hook, "to_folder": place.config / "hooks",
            "to_home": place.root / "home", "bin/near": place.config / "hooks/live_check.py",
            "project/near": place.config / "hooks/live_check.py"}.items():
        link(place.root / name, target)


def _register(place, *commands, name=LOCATIONS[1], event="PostToolUse"):
    """Put the commands into a settings file; `{root}` stands for the root folder."""
    filled = [item.replace("{root}", str(place.root)) if isinstance(item, str) else item
              for item in commands]
    return write(place.root / name, hook_settings(*filled, event=event))


# --- check 6: commands that are not clear -----------------------------------


@pytest.mark.parametrize("command", [
    "bash $UNKNOWN_DIR/run.sh",
    "bash $HOME/.claude/hooks/ret*.py",
    "bash $HOME/.claude/hooks/../run.sh",
    "echo `date`",
    'cd "$HOME/.claude/hooks" && bash retired-*.sh',
    "cd /opt && bash run.sh",
    "pushd /opt && bash run.sh",
    "popd && bash run.sh",
    "chdir /opt && bash run.sh",
    "env -C subdir bash ./launch",
    "make -Csubdir",
    "make -C$HOME/.claude/hooks",
    "env --chdir=/opt bash run.sh",
    "tool --directory /opt run",
    "tool --cwd=/opt run",
    "bash ./tools/gone.sh",
    "bash tools/presen.sh",
    {"command": "bash", "args": ["$UNKNOWN_DIR/run.sh"]},
    {"command": "env", "args": ["-C", "subdir", "run"]},
])
def test_command_that_is_not_clear_puts_the_move_by_hand(place, plan, links, command):
    assert_would_apply(plan(place.hook))
    settings = _register(place, "true", command, "bash ./tools/present.sh")

    assert_by_hand(plan(place.hook), place.hook, UNCLEAR, settings, "PostToolUse")


@pytest.mark.parametrize("command", [
    "python3 ~/.claude/hooks/live_check.py",
    "python3 $CLAUDE_CONFIG_DIR/hooks/live_check.py",
    "python3 $HOME/.claude/hooks/retired_guar.py",
    "bash retired guard",
    "bash ./tools/present.sh",
    "bash tools/present.sh",
    "bash $CLAUDE_PROJECT_DIR/tools/present.sh",
    "cdx run && pushdown now",
    "lint --cache --color=auto",
    "run-parts /opt/hooks_old",
    "run-parts $HOME/.claude/skills",
    "bash ./near",
    "bash near",
    "bash {root}/bin/near",
    {"command": "python3", "args": ["$HOME/.claude/hooks/live_check.py", "--all"]},
])
def test_clear_command_for_something_else_does_not_stop_the_move(place, plan, links, command):
    _register(place, "true", command)

    assert_would_apply(plan(place.hook))


@pytest.mark.parametrize("make", [
    pytest.param(lambda size: ("s3cr3t " * size)[:size], id="command"),
    # A whole args string is one path, so only its repeated slashes make it long.
    pytest.param(lambda size: {"command": "run", "args": [
        "--all", "/opt".ljust(size - len("s3cr3t"), "/") + "s3cr3t"]}, id="args"),
])
def test_command_over_the_length_limit_puts_the_move_by_hand(place, plan, make):
    _register(place, "true", make(tombstones.MAX_COMMAND))
    assert_would_apply(plan(place.hook))
    _register(place, "true", make(tombstones.MAX_COMMAND + 1))
    outcome = plan(place.hook)

    assert_by_hand(outcome, place.hook, UNCLEAR)
    assert "s3cr3t" not in outcome.out + outcome.err


# --- check 7: commands that need the target ---------------------------------


@pytest.mark.parametrize("command", [
    "python3 $HOME/.claude/hooks/retired_guard.py",
    "python3 ~/.claude/hooks/retired_guard.py --all",
    "python3 $CLAUDE_CONFIG_DIR/hooks/retired_guard.py",
    "run-retired_guard --now",
    "bash RETIRED_GUARD.sh",
    "run-parts $HOME/.claude/hooks",
    "run-parts $HOME/.claude/hooks/",
    "run-parts /opt/Hooks",
    "run-parts {root}/to_folder",
    "backup $HOME",
    "backup {root}/to_home",
    "bash {root}/bin/guard",
    "bash ./launch",
    "bash launch",
    "bash tools/start",
    {"command": "python3", "args": ["$HOME/.claude/hooks/retired_guard.py"]},
    {"command": "python3", "args": ["-m", "retired_guard"]},
])
def test_command_that_reaches_the_hook_puts_the_move_by_hand(place, plan, links, command):
    assert_would_apply(plan(place.hook))
    settings = _register(place, "true", command, "bash ./tools/present.sh")

    assert_by_hand(plan(place.hook), place.hook, COMMAND, settings, "PostToolUse")


@pytest.mark.parametrize("command, reason", [
    ("bash $UNKNOWN_DIR/run.sh", UNCLEAR), ("python3 ~/.claude/hooks/retired_guard.py", COMMAND)])
@pytest.mark.parametrize("name, event", list(zip(LOCATIONS, EVENTS)))
def test_reason_names_the_settings_file_and_the_event_of_the_command(
        place, plan, command, reason, name, event):
    assert_would_apply(plan(place.hook))
    settings = _register(place, command, name=name, event=event)

    assert_by_hand(plan(place.hook), place.hook, reason, settings, event)


@pytest.mark.parametrize("command, reason", [
    ("bash $UNKNOWN_DIR/run.sh", UNCLEAR), ("python3 ~/.claude/hooks/retired_guard.py", COMMAND)])
@pytest.mark.parametrize("name", LOCATIONS)
def test_command_of_the_status_line_is_checked_as_a_hook_command(
        place, plan, command, reason, name):
    def status_line(text):
        return json.dumps({"statusLine": {"type": "command", "command": text}})

    settings = write(place.root / name, status_line("python3 ~/.claude/hooks/live_check.py"))
    assert_would_apply(plan(place.hook))
    write(settings, status_line(command))

    assert_by_hand(plan(place.hook), place.hook, reason, settings, "statusLine")


@pytest.mark.parametrize("command, needed", [
    ("run-parts $HOME/.claude/skills", True),
    ("bash $HOME/.claude/skills/deep_search/scripts/run.sh", True),
    ("bash {root}/bin/helper.sh", True),
    ("run-parts $HOME/.claude/hooks", False),
    ("bash $HOME/.claude/skills/deep_searc/run.sh", False),
    ("bash {root}/bin/other.sh", False),
])
def test_command_that_reaches_into_the_skill_puts_the_move_by_hand(place, plan, command, needed):
    link(place.root / "bin/helper.sh", write(place.skill / "scripts/run.sh"))
    link(place.root / "bin/other.sh", write(place.config / "skills/other_tool/run.sh"))
    assert_would_apply(plan(place.skill))
    _register(place, command)
    outcome = plan(place.skill)

    if needed:
        assert_by_hand(outcome, place.skill, COMMAND)
    else:
        assert_would_apply(outcome)


def test_command_that_only_passes_through_a_linked_target_needs_it(place, plan):
    impl = write(place.root / "store/impl.py")
    target = link(place.config / "hooks/linked_rule.py", impl)
    link(place.root / "bin/chain", target)

    _register(place, "python3 {root}/store/impl.py")
    assert_would_apply(plan(target))
    _register(place, "python3 {root}/bin/chain")
    assert_by_hand(plan(target), target, COMMAND)


def test_target_below_a_linked_config_dir_is_compared_by_its_real_path(place, plan, links):
    config = link(place.root / "conf", place.config)
    target = config / "hooks/retired_guard.py"

    assert_would_apply(plan(target, config=config))
    _register(place, "bash {root}/bin/guard")
    assert_by_hand(plan(target, config=config), target, COMMAND)


@pytest.mark.parametrize("command, texts", [
    ("TOKEN=s3cr3t python3 ~/.claude/hooks/retired_guard.py", [COMMAND]),
    ("TOKEN=s3cr3t bash $UNKNOWN_DIR/run.sh", [UNCLEAR]),
    (f'python3 "/opt/s3cr3t{"x" * 300}"', ["OSError", os.strerror(errno.ENAMETOOLONG)]),
])
def test_output_never_holds_the_text_of_a_command(place, plan, command, texts):
    assert_would_apply(plan(place.hook))
    _register(place, command)
    outcome = plan(place.hook)

    assert_by_hand(outcome, place.hook, *texts)
    assert "s3cr3t" not in outcome.out + outcome.err


# --- check 8: files that name the target ------------------------------------


@pytest.mark.parametrize("name", SEARCHED)
def test_file_that_names_the_target_puts_the_move_by_hand(place, plan, name):
    path = write(place.root / name, "retired guard, retired_guar, tired_guard\n")
    assert_would_apply(plan(place.hook))

    for text in ("import retired_guard\n", "x\nRun Retired_Guard.PY", b"\xff\0retired_\xffguard"):
        write(path, text)
        assert_by_hand(plan(place.hook), place.hook, FILES, path)


@pytest.mark.parametrize("name", [
    "home/.claude/hooks/x.log", "home/.claude/hooks/.ruff_cache/x.py",
    "home/.claude/hooks/__pycache__/x.pyc", "home/.claude/hooks/lib/probe-cache.json",
    "project/.claude/agents/.x_cache/a.md", "home/.claude/skills/other_tool/notes.md",
    "home/.claude/CLAUDE.md", "home/.claude/plugins/x.py", "project/CLAUDE.md",
])
def test_name_in_a_log_a_cache_or_an_unsearched_file_is_ignored(place, plan, name):
    write(place.root / name, "import retired_guard\n")

    assert_would_apply(plan(place.hook))


def test_text_of_the_target_itself_is_ignored(place, plan):
    write(place.hook, "# retired_guard\n")
    write(place.skill / "scripts/deep_search.py", "# deep_search\n")

    assert_would_apply(plan(place.hook, place.skill), count=2)


@pytest.mark.parametrize("name", LOCATIONS)
@pytest.mark.parametrize("text", [
    '{"env": {"GUARD": "retired_guard"}}', '{"env": {"GUARD": "\\u0072etired_guard"}}',
    '{"retired_guard": true}', '{"statusLine": {"note": "retired_guard"}}'])
def test_settings_key_that_names_the_target_puts_the_move_by_hand(place, plan, name, text):
    settings = write(place.root / name, '{"env": {"GUARD": "retired_guar"}}')
    assert_would_apply(plan(place.hook))
    write(settings, text)

    assert_by_hand(plan(place.hook), place.hook, FILES, settings)


@pytest.mark.parametrize("name", SEARCHED)
def test_file_that_names_the_skill_puts_the_move_by_hand(place, plan, name):
    path = write(place.root / name, "Use deep search, deep_searc.\n")
    assert_would_apply(plan(place.skill))
    write(path, "Use deep_search.\n")

    assert_by_hand(plan(place.skill), place.skill, FILES, path)


def test_skill_that_an_agent_or_a_settings_key_names_is_by_hand(place, plan):
    assert_would_apply(plan(place.skill))
    agent = write(place.config / "agents/helper.md", skill_text("helper") + "Use deep_search.\n")
    settings = write(place.root / LOCATIONS[1], json.dumps({"skills": {"deep_search": "on"}}))

    assert_by_hand(plan(place.skill), place.skill, FILES, agent, settings)


@pytest.mark.parametrize("count", [1, 10, 12])
def test_reason_lists_at_most_ten_files_and_then_the_count(place, plan, count):
    for letter in "abcdefghijkl"[:count]:
        write(place.config / f"hooks/needer_{letter}.sh", "retired_guard\n")
    reason = assert_by_hand(plan(place.hook), place.hook, FILES)

    listed = re.findall(r"needer_\w\.sh", reason)
    assert len(listed) == len(set(listed)) == min(count, 10)
    if count > 10:
        assert str(count) in re.sub(r"\S*needer_\w\.sh", "", reason)


def test_control_character_in_a_listed_file_name_is_escaped(place, plan):
    write(place.config / "hooks/run\x1b[31m.sh", "retired_guard\n")
    outcome = plan(place.hook)

    assert_by_hand(outcome, place.hook, FILES, "[31m.sh")
    assert "\x1b" not in outcome.out


def test_config_dir_that_is_also_the_project_folder_is_searched_once(place, plan):
    home = place.root / "home"
    assert_would_apply(plan(place.hook, project=home))
    path = write(place.config / "hooks/dispatch.py", "import retired_guard\n")

    reason = assert_by_hand(plan(place.hook, project=home), place.hook, FILES)
    assert reason.count(str(path)) == 1


# --- check 8: files of the same name ----------------------------------------


@pytest.mark.parametrize("near, same", [
    ("home/.claude/hooks/retired_guards.sh", "home/.claude/hooks/retired_guard.sh"),
    ("home/.claude/hooks/lib/guard.sh", "home/.claude/hooks/lib/retired_guard.sh"),
    ("project/.claude/hooks/retired.js", "project/.claude/hooks/Retired_Guard.js"),
])
def test_file_with_the_stem_of_the_hook_puts_the_move_by_hand(place, plan, near, same):
    write(place.root / near)
    assert_would_apply(plan(place.hook))
    path = write(place.root / same)

    assert_by_hand(plan(place.hook), place.hook, FILES, path)


@pytest.mark.parametrize("near, same", [
    ("project/.claude/skills/deep_search_2/SKILL.md",
     "project/.claude/skills/deep_search/SKILL.md"),
    ("project/.claude/skills/search/SKILL.md", "project/.claude/skills/Deep_Search/SKILL.md"),
    ("home/.claude/commands/search.md", "home/.claude/commands/deep_search.md"),
])
def test_definition_with_the_name_of_the_skill_puts_the_move_by_hand(place, plan, near, same):
    text = "---\ndescription: text\n---\n"
    write(place.root / near, text)
    assert_would_apply(plan(place.skill))
    path = write(place.root / same, text)

    assert_by_hand(plan(place.skill), place.skill, FILES, path)


def test_hook_file_that_differs_only_in_case_puts_the_move_by_hand(place, plan):
    if (place.config / "HOOKS").exists():
        pytest.skip("the disk ignores case")
    assert_would_apply(plan(place.hook))
    path = write(place.config / "hooks/Retired_Guard.py", "import retired_guard\n")

    assert_by_hand(plan(place.hook), place.hook, FILES, path)


# --- check 8: links that reach the target -----------------------------------


@pytest.mark.parametrize("name", [
    "home/.claude/hooks/live.py", "home/.claude/hooks/lib/live.py", "home/.claude/agents/live.md",
    "project/.claude/hooks/live.py"])
def test_link_to_the_hook_puts_the_move_by_hand(place, plan, name):
    path = link(place.root / name, place.config / "hooks/live_check.py")
    assert_would_apply(plan(place.hook))
    link(path, os.path.relpath(str(place.hook), str(path.parent)))

    assert_by_hand(plan(place.hook), place.hook, FILES, path)


@pytest.mark.parametrize("name, near, target", [
    ("home/.claude/skills/live", "other_tool", "deep_search"),
    ("home/.claude/skills/live", "other_tool/scripts", "deep_search/scripts"),
    ("home/.claude/skills/live/SKILL.md", "../other_tool/SKILL.md", "../deep_search/SKILL.md"),
    ("home/.claude/hooks/live.py", "../skills/other_tool/scripts/run.py",
     "../skills/deep_search/../other_tool/scripts/run.py"),
    ("project/.claude/skills/live", "{config}/skills/other_tool", "{config}/skills/deep_search"),
])
def test_link_into_or_through_the_skill_puts_the_move_by_hand(place, plan, name, near, target):
    # Without a `name`, only the link itself shows that the target is needed.
    write(place.skill / "SKILL.md", "---\ndescription: text\n---\n")
    for skill in ("deep_search", "other_tool"):
        write(place.config / "skills" / skill / "scripts/run.py")
    path = link(place.root / name, near.format(config=place.config))
    assert_would_apply(plan(place.skill))
    link(path, target.format(config=place.config))

    assert_by_hand(plan(place.skill), place.skill, FILES, path)


def test_link_that_passes_through_a_linked_target_puts_the_move_by_hand(place, plan):
    impl = write(place.root / "store/impl.py")
    target = link(place.config / "hooks/linked_rule.py", impl)
    path = link(place.config / "hooks/live.py", impl)
    assert_would_apply(plan(target))
    link(path, "linked_rule.py")

    assert_by_hand(plan(target), target, FILES, path)


def test_dispatcher_that_is_a_link_to_a_file_elsewhere_is_read(place, plan):
    store = write(place.root / "store/run.py", "import live_check\n")
    path = link(place.config / "hooks/run.py", store)
    assert_would_apply(plan(place.hook))
    write(store, "import retired_guard\n")

    assert_by_hand(plan(place.hook), place.hook, FILES, path)


# --- check 8: what cannot be searched ---------------------------------------


@pytest.mark.parametrize("name", [
    "home/.claude/agents/sub/probe.md", "home/.claude/commands/check.md",
    "home/.claude/skills/other_tool/SKILL.md", "project/.claude/agents/probe.md",
    "project/.claude/skills/own_tool/SKILL.md"])
@pytest.mark.parametrize("text", [
    pytest.param(skill_text("x", "hooks:\n  Stop: []\n"), id="hooks key"),
    pytest.param("---\nname: x\n", id="open fence"),
])
def test_definition_with_hooks_or_unreadable_keys_puts_moves_by_hand(place, plan, name, text):
    path = write(place.root / name, skill_text("x", "webhooks: y\n"))
    for other in ("hooks/notes.md", "agents/notes.txt"):
        write(place.config / other, text)
    assert_would_apply(plan(place.hook, place.skill), count=2)
    write(path, text)

    assert_by_hand(plan(place.hook), place.hook, SEARCH, path)
    assert_by_hand(plan(place.skill), place.skill, SEARCH, path)


@pytest.mark.parametrize("name", [
    "home/.claude/hooks/more", "home/.claude/hooks/lib/more", "home/.claude/agents/more",
    "home/.claude/commands/more", "project/.claude/hooks/more"])
@pytest.mark.parametrize("target", ["store/pack", "store/gone"])
def test_linked_folder_and_broken_link_put_the_move_by_hand(place, plan, name, target):
    path = link(place.root / name, write(place.root / "store/pack/run.sh"))
    assert_would_apply(plan(place.hook))
    link(path, place.root / target)

    assert_by_hand(plan(place.hook), place.hook, SEARCH, path)


@pytest.mark.parametrize("name", [
    "home/.claude/agents", "home/.claude/commands", "project/.claude/hooks"])
def test_search_folder_that_is_itself_a_link_is_searched(place, plan, name):
    (place.root / name).rename(place.root / "store")
    link(place.root / name, place.root / "store")
    path = write(place.root / name / "run.sh", "import live_check\n")
    assert_would_apply(plan(place.hook))
    write(path, "import retired_guard\n")

    assert_by_hand(plan(place.hook), place.hook, FILES, path)


def test_file_over_the_size_limit_puts_the_move_by_hand(place, plan):
    write(place.config / "hooks/run.log", b"x" * (tombstones.MAX_BYTES + 1))
    path = write(place.config / "hooks/data.bin", b"x" * tombstones.MAX_BYTES)
    assert_would_apply(plan(place.hook))
    write(path, b"x" * (tombstones.MAX_BYTES + 1))

    assert_by_hand(plan(place.hook), place.hook, SEARCH, path)


def test_more_entries_than_the_limit_in_both_folders_put_the_move_by_hand(place, plan):
    folders = [place.config / "hooks/logs", place.project / ".claude/hooks/logs"]
    for folder in folders:
        for number in range(2_400):
            write(folder / f"{number}.log", "")
    assert fix_findings.MAX_ENTRIES == 5_000
    assert_would_apply(plan(place.hook))
    for number in range(300):
        write(folders[1] / f"more-{number}.log", "")

    assert_by_hand(plan(place.hook), place.hook, SEARCH)


@pytest.mark.parametrize("name", [
    "home/.claude/hooks/pipe", "project/.claude/agents/pipe.md",
    "home/.claude/skills/piped/SKILL.md"])
def test_pipe_in_the_searched_folders_does_not_block(place, manifest, name):
    assert_would_apply(run_script(place, manifest))
    path = place.root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    os.mkfifo(str(path))

    assert_by_hand(run_script(place, manifest), place.hook, SEARCH, path)


@not_as_root
@pytest.mark.parametrize("name, mode", [
    ("home/.claude/hooks", 0o300), ("home/.claude/agents", 0o300),
    ("home/.claude/commands", 0o300), ("home/.claude/skills", 0o300),
    ("project/.claude/hooks", 0o300), ("home/.claude/hooks/live_check.py", 0)])
def test_missing_read_permission_puts_the_move_by_hand(place, plan, name, mode):
    path = place.root / name
    before = path.stat().st_mode
    assert_would_apply(plan(place.hook))
    path.chmod(mode)
    try:
        assert_by_hand(plan(place.hook), place.hook,
                       "PermissionError", os.strerror(errno.EACCES))
    finally:
        path.chmod(before)


# --- check 8: moves that the plan already counted ---------------------------


def test_file_that_the_plan_moves_earlier_no_longer_needs_the_target(place, plan):
    loader = write(place.config / "hooks/old_loader.py", "import retired_guard\n")

    assert_would_apply(plan(loader, place.hook), count=2)
    outcome = plan(place.hook, loader)
    assert outcome.lines[-1] == "would apply 1, nothing to do 0, by hand 1"
    [(target, reason)] = outcome.by_hand()
    assert target == str(place.hook)
    assert FILES in reason and str(loader) in reason


def test_skill_that_the_plan_moves_earlier_no_longer_needs_the_target(place, plan):
    write(place.skill / "SKILL.md", skill_text("deep_search") + "Run retired_guard.\n")

    assert_would_apply(plan(place.skill, place.hook), count=2)
    assert plan(place.hook, place.skill).lines[-1] == "would apply 1, nothing to do 0, by hand 1"


def test_file_that_stays_by_hand_still_needs_the_target(place, plan):
    loader = write(place.config / "hooks/old_loader.py", "import retired_guard\n")
    _register(place, "python3 $HOME/.claude/hooks/old_loader.py")
    outcome = plan(loader, place.hook)

    assert outcome.lines[-1] == "would apply 0, nothing to do 0, by hand 2"
    assert [target for target, _ in outcome.by_hand()] == [str(loader), str(place.hook)]
    assert COMMAND in outcome.by_hand()[0][1]
    assert FILES in outcome.by_hand()[1][1]


# --- command line -----------------------------------------------------------


def test_defaults_are_the_config_dir_of_the_home_and_the_current_folder(
        place, cli, manifest, monkeypatch):
    needs = write(place.project / ".claude/hooks/run.sh", "import retired_guard\n")
    (place.root / "elsewhere").mkdir()

    monkeypatch.chdir(place.root / "elsewhere")
    assert_would_apply(cli("--plan", manifest))
    monkeypatch.chdir(place.project)
    assert_by_hand(cli("--plan", manifest), place.hook, "other files need it", needs)


def test_config_dir_of_the_environment_replaces_the_one_of_the_home(
        place, cli, manifest, monkeypatch):
    other = write(place.root / "conf/hooks/old_rule.py")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(place.root / "conf"))
    monkeypatch.chdir(place.project)

    assert_by_hand(cli("--plan", manifest), place.hook, WRONG_PLACE)
    write(manifest, manifest_text(other))
    assert_would_apply(cli("--plan", manifest))


def test_given_folders_are_used_also_when_relative(place, cli, manifest, monkeypatch):
    other = write(place.root / "conf/hooks/old_rule.py")
    needs = write(place.project / ".claude/hooks/run.sh", "import old_rule\n")
    write(manifest, manifest_text(other))
    monkeypatch.chdir(place.root)

    assert_by_hand(cli("--plan", manifest), other, WRONG_PLACE)
    assert_would_apply(cli("--plan", "manifest.json", "--config-dir", "conf"))
    assert_by_hand(cli("--plan", manifest, "--config-dir", "conf", "--project-dir", "project"),
                   other, "other files need it", needs)


@pytest.mark.parametrize("extra", [["--force"], ["--classification", "narrowing"], ["extra"]])
def test_unknown_option_is_a_usage_error(cli, manifest, extra):
    assert_would_apply(cli("--plan", manifest))
    outcome = cli("--plan", manifest, *extra)

    assert (outcome.code, outcome.out) == (2, "")
    assert outcome.err


@pytest.mark.parametrize("argv", [[], ["--plan"], ["--config-dir", "/"]])
def test_missing_mode_or_manifest_is_a_usage_error(cli, argv):
    outcome = cli(*argv)

    assert (outcome.code, outcome.out) == (2, "")
    assert outcome.err


@pytest.mark.parametrize("content", [
    b"", b"{", b"\xff\xfe", b"[]", b'{"version": 2, "actions": []}', b'{"version": 1}',
    b'{"version": 1, "actions": [{"action": "delete", "target": "/x", "source_finding": "T"}]}',
    b'{"version": 1, "actions": [{"action": "trash-path", "target": "/x"}]}',
])
def test_invalid_manifest_stops_with_exit_2(cli, manifest, content):
    assert_stopped(cli("--plan", write(manifest, content)), 2)


def test_manifest_that_cannot_be_read_stops_with_exit_2(place, cli):
    assert_stopped(cli("--plan", place.root / "gone.json"), 2)
    assert_stopped(cli("--plan", place.config), 2)


def test_manifest_over_the_size_limit_stops_with_exit_2(place, cli, manifest):
    text = manifest_text(place.hook)
    write(manifest, text.ljust(tombstones.MAX_BYTES))
    assert_would_apply(cli("--plan", manifest))
    write(manifest, text.ljust(tombstones.MAX_BYTES + 1))

    assert_stopped(cli("--plan", manifest), 2)


def test_missing_config_dir_stops_with_exit_2(place, cli, manifest):
    assert_stopped(cli("--plan", manifest, "--config-dir", place.root / "home/.claud"), 2)


@pytest.mark.parametrize("option, folder", [
    ("--config-dir", "home/x/../.claude"), ("--project-dir", "to_project/.."),
    ("--project-dir", "../root/project"), ("--project-dir", "..")])
def test_parent_segment_in_a_folder_option_stops_with_exit_2(
        place, cli, manifest, monkeypatch, option, folder):
    monkeypatch.chdir(place.root)
    (place.root / "home/x").mkdir()
    link(place.root / "to_project", place.project)

    assert_stopped(cli("--plan", manifest, option, folder), 2)


@pytest.mark.parametrize("name", ["a..b", "..b", "b.."])
def test_dots_inside_a_folder_name_are_fine(place, cli, manifest, name):
    (place.root / name).mkdir()

    assert_would_apply(cli("--plan", manifest, "--project-dir", place.root / name))


@pytest.mark.parametrize("name, code", [
    ("con fig", 0), ("con'fig", 0), ("con|fig", 2), ('con"fig', 2), ("con$fig", 2),
    ("con>fig", 2), ("con`fig", 2), ("con\\fig", 2), ("con\nfig", 2), ("con\x1bfig", 2),
    ("con\rfig", 2), ("con\tfig", 2), ("con\x01fig", 2), ("con\x85fig", 2),
    ("con\u2028fig", 2)])
def test_unsafe_character_in_the_config_dir_stops_with_exit_2(place, cli, manifest, name, code):
    target = write(place.root / name / "hooks/old_rule.py")
    write(manifest, manifest_text(target))
    outcome = cli("--plan", manifest, "--config-dir", place.root / name)

    if code:
        assert_stopped(outcome, code)
        assert "\x1b" not in outcome.err
    else:
        assert_would_apply(outcome)
