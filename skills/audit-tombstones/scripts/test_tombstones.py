"""Tests for tombstones: register parse, survivor checks, report, CLI, example register."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

import tombstones

TODAY = date(2026, 12, 1)
EXAMPLE = (Path(__file__).resolve().parents[1] / "references"
           / "tombstones.example.json")
GREEN = "tombstones: green, 1 tracked, no survivors"
INCOMPLETE = "- [INFO] tombstone check incomplete: "


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    """Isolated HOME, config, project and hooks dirs; the env config dir is a decoy."""
    dirs = {name: tmp_path / name for name in ("home", "cfg", "project", "hooks")}
    for path in dirs.values():
        path.mkdir()
    monkeypatch.setenv("HOME", str(dirs["home"]))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "decoy"))
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    return SimpleNamespace(**dirs, register=tmp_path / "state" / "tombstones.json")


def _entry(*artifacts, name="pidash", decided_on="2026-07-13", successor="tracon"):
    return {"name": name, "decided_on": decided_on, "successor": successor,
            "artifacts": [str(a) for a in artifacts]}


def _register(env, *entries) -> None:
    env.register.parent.mkdir(exist_ok=True)
    env.register.write_text(json.dumps(list(entries)))


def _hook(command: str, *args: str) -> dict:
    hook = {"type": "command", "command": command}
    return {**hook, "args": list(args)} if args else hook


def _settings(path: Path, *hooks: dict, event: str = "Stop") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    groups = [{"matcher": "", "hooks": [hook]} for hook in hooks]
    path.write_text(json.dumps({"hooks": {event: groups}}))
    return path


def _touch(folder: Path, *names: str) -> list[Path]:
    paths = [folder / name for name in names]
    for path in paths:
        path.write_text("x")
    return paths


def _run(env) -> str:
    return tombstones.run(env.register, env.cfg, env.project, TODAY).strip()


def _lines(report: str) -> list[str]:
    return [line for line in report.splitlines() if line.startswith("- [")]


def _high(settings, pattern, event="Stop") -> str:
    return (f"- [HIGH] pidash: dead since 2026-07-13 (141 days), still registered: "
            f"{event} hook matches {pattern} ({settings}) — "
            "remove it (successor: tracon)")


def _medium(path) -> str:
    return (f"- [MEDIUM] pidash: dead since 2026-07-13 (141 days), still on disk "
            f"({path}) — remove it (successor: tracon)")


def _counts(summary: str) -> dict[str, int]:
    """Non-zero count per severity, written either "1 HIGH" or "HIGH: 1"."""
    label = "(CRITICAL|HIGH|MEDIUM|LOW|INFO)"
    before_label = summary[:re.search(label, summary).start()]
    if re.search(r"\d[\s*\[]*$", before_label):
        pairs = [(name, n) for n, name in
                 re.findall(rf"(\d+)[\s*\[]*{label}", summary)]
    else:
        pairs = re.findall(rf"{label}[\s*\]:=(]*(\d+)", summary)
    return {name: int(n) for name, n in pairs if int(n)}


def _report_for(env, pattern: str, *hooks: dict) -> str:
    """Report for one pidash entry with one pattern against the given Stop hooks."""
    _register(env, _entry(pattern))
    _settings(env.cfg / "settings.json", *hooks)
    return _run(env)


# --- register ---------------------------------------------------------------


@pytest.mark.parametrize("content", [None, "", " \n\t\n", "[]"])
def test_missing_or_empty_register_says_nothing_tracked_and_exits_zero(
        env, capsys, content):
    if content is not None:
        _register(env)
        env.register.write_text(content)

    code = tombstones.main(["--register", str(env.register)])

    out, err = capsys.readouterr()
    assert (code, out.splitlines(), err) == (0, ["no tombstones tracked"], "")


@pytest.mark.parametrize("content", [
    pytest.param(b"{not json", id="bad json"),
    pytest.param(b'{"name": "pidash"}', id="object"),
    pytest.param(b"null", id="null"),
    pytest.param(b'["\xff\xfe"]', id="not utf-8"),
    pytest.param(b"[" * 100_000, id="deep nesting"),
    pytest.param(None, id="directory"),
])
def test_unusable_register_raises_and_exits_one_with_one_stderr_line(
        env, capsys, content):
    env.register.parent.mkdir()
    if content is None:
        env.register.mkdir()
    else:
        env.register.write_bytes(content)

    with pytest.raises(tombstones.RegisterError):
        tombstones.load_register(env.register)
    code = tombstones.main(["--register", str(env.register)])

    out, err = capsys.readouterr()
    assert (code, out) == (1, "")
    assert len(err.splitlines()) == 1 and err.strip()


def test_valid_entries_load_in_order_with_raw_artifacts(env):
    _register(env, _entry("~/.pidash", "pidash*"),
              _entry("$HOME/x", name="lantern", decided_on="2025-02-28", successor=""))

    assert tombstones.load_register(env.register) == ([
        tombstones.Tombstone(
            "pidash", date(2026, 7, 13), "tracon", ("~/.pidash", "pidash*")),
        tombstones.Tombstone("lantern", date(2025, 2, 28), "", ("$HOME/x",)),
    ], [])


# "/etc" exists everywhere, so a malformed entry that is still checked adds a finding.
@pytest.mark.parametrize("bad", [
    "pidash",
    _entry("/etc", "/hooks/**/x.py"),
    _entry("/etc", "/hooks/a\0b"),
    _entry("/etc", "hooks/x.py"),
    _entry("/etc", "~nobody/x.py"),
    _entry("/etc", ""),
    _entry(),
    {**_entry(), "artifacts": "/etc"},
    {**_entry(), "artifacts": ["/etc", 5]},
    _entry("/etc", name=""),
    {"decided_on": "2026-07-13", "successor": "", "artifacts": ["/etc"]},
    {**_entry("/etc"), "successor": None},
    _entry("/etc", decided_on="2026-7-13"),
    _entry("/etc", decided_on="20260713"),
    _entry("/etc", decided_on="2026-02-30"),
    {**_entry("/etc"), "decided_on": 20260713},
    {**_entry("/etc"), "decided_on": None},
    {"name": "pidash", "successor": "", "artifacts": ["/etc"]},
])
def test_malformed_entry_is_reported_and_later_entries_still_run(env, bad):
    [survivor] = _touch(env.hooks, "old.py")
    _register(env, bad, _entry(survivor))

    first, second = _lines(_run(env))

    assert first == _medium(survivor)
    assert re.match(r"- \[MEDIUM\] malformed tombstone #\d+: \S", second)
    assert f"({env.register})" in second


def test_malformed_index_follows_the_position_in_the_register(env):
    _register(env, _entry(), _entry("/gone/a"), _entry("/gone/b"), _entry())

    found = [int(n) for n in re.findall(r"malformed tombstone #(\d+)", _run(env))]

    assert len(found) == 2
    assert found[1] - found[0] == 3


# --- survivors on disk ------------------------------------------------------


@pytest.mark.parametrize("count", [1, 3])
def test_all_artifacts_gone_is_one_green_line_with_the_tracked_count(env, count):
    _touch(env.hooks, "pidas.py", "live.py")
    _settings(env.cfg / "settings.json", _hook("python3 /hooks/live.py"))
    _register(env, *[_entry(env.hooks / f"*pidash{n}*", f"dead{n}*")
                     for n in range(count)])

    assert _run(env) == f"tombstones: green, {count} tracked, no survivors"


@pytest.mark.parametrize("name, decided_on, successor, age, shown", [
    ("pidash", "2026-07-13", "tracon", 141, "tracon"),
    ("lantern", "2025-12-01", "", 365, "none"),
    ("early", "2026-12-11", "tower", -10, "tower"),
])
def test_glob_survivors_are_medium_with_age_and_successor(
        env, name, decided_on, successor, age, shown):
    hits = _touch(env.hooks, "pidash.py", "old-pidash-x.py")
    others = _touch(env.hooks, "pidas.py", ".pidash-hidden", "live.py")
    glob = env.hooks / "*pidash*"
    _register(env, _entry(glob, hits[0], name=name, decided_on=decided_on,
                          successor=successor))

    lines = _lines(_run(env))

    assert sorted(lines) == sorted(
        f"- [MEDIUM] {name}: dead since {decided_on} ({age} days), still on disk "
        f"({path}) — remove it (successor: {shown})" for path in hits)
    assert all(path.exists() for path in hits + others)


def test_bracket_pattern_reports_the_literal_name_and_the_glob_match(env):
    hits = _touch(env.hooks, "hook[1].py", "hook1.py")
    _touch(env.hooks, "hook2.py")
    _register(env, _entry(env.hooks / "hook[1].py"))

    assert sorted(_lines(_run(env))) == sorted(_medium(path) for path in hits)


@pytest.mark.parametrize("pattern, expected", [
    ("*/old.py", ["a/old.py", "b/old.py"]),
    ("a/old.p?", ["a/old.py"]),
    ("a", ["a"]),
    ("*.py", []),
    (".hid*", [".hidden"]),
    ("link*", ["link"]),
    ("missing/*", []),
    ("note/old.py", []),
])
def test_disk_walk_matches_by_segment(env, pattern, expected):
    for folder in ("a", "b", "a/sub", ".hidden"):
        (env.hooks / folder).mkdir()
        _touch(env.hooks / folder, "old.py", "old.pyc")
    _touch(env.hooks, "note")
    (env.hooks / "link").symlink_to(env.hooks / "gone")

    matches, problems = tombstones.filesystem_survivors(f"{env.hooks}/{pattern}")

    assert sorted(matches) == [f"{env.hooks}/{name}" for name in expected]
    assert problems == []


# --- incomplete checks ------------------------------------------------------


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores directory modes")
@pytest.mark.parametrize("name", ["old.py", "*.py"])
def test_unreadable_directory_is_info_and_never_green(env, name):
    locked, readable = env.hooks / "locked", env.hooks / "open"
    locked.mkdir()
    readable.mkdir()
    [survivor] = _touch(readable, "old.py")
    _register(env, _entry(env.hooks / "*" / name))
    locked.chmod(0o000)
    try:
        report = _run(env)
    finally:
        locked.chmod(0o700)

    first, *rest = _lines(report)
    assert first == _medium(survivor)
    assert rest
    assert all(line.startswith(f"{INCOMPLETE}cannot read {locked}") for line in rest)
    assert "tombstones: green" not in report


def test_exhausted_budget_keeps_found_matches_and_is_info(env, monkeypatch):
    _touch(env.hooks, *[f"pidash{n}" for n in range(50)])
    pattern = f"{env.hooks}/pidash*"
    monkeypatch.setattr(tombstones, "MAX_ENTRIES", len(env.hooks.parts) + 10)
    _register(env, _entry(pattern))

    matches, problems = tombstones.filesystem_survivors(pattern)
    lines = _lines(_run(env))

    assert 0 < len(matches) < 50
    assert problems == [f"search budget exhausted: {pattern}"]
    assert len(lines) == len(matches) + 1
    assert lines[-1].startswith(f"{INCOMPLETE}search budget exhausted: {pattern}")


@pytest.mark.parametrize("files, over", [(100, False), (101, True)])
def test_matches_past_one_hundred_are_dropped_with_a_problem(env, files, over):
    _touch(env.hooks, *[f"pidash{n}" for n in range(files)])
    pattern = f"{env.hooks}/pidash*"

    matches, problems = tombstones.filesystem_survivors(pattern)

    assert len(set(matches)) == len(matches) == 100
    assert problems == ([f"more than 100 matches: {pattern}"] if over else [])


@pytest.mark.parametrize("content", [
    b"{not json",
    b'{"a": "\xff"}',
    b"[]",
    b'{"hooks": []}',
    b'{"hooks": {"Stop": "x"}}',
    b'{"hooks": {"Stop": [{"hooks": "x"}]}}',
    b'{"hooks": {"Stop": [{"hooks": [{"type": "command", "command": 5}]}]}}',
    b'{"hooks": {"Stop": [{"hooks": [{"command": "x", "args": "y"}]}]}}',
    b'{"hooks": {"Stop": [{"hooks": [{"command": "x", "args": [5]}]}]}}',
    b'{"statusLine": {"command": ["x"]}}',
    pytest.param(None, id="symlink loop"),
])
def test_unusable_settings_file_is_info_and_never_green(env, content):
    _register(env, _entry("/gone/pidash"))
    settings = env.cfg / "settings.local.json"
    if content is None:
        settings.symlink_to(settings)
    else:
        settings.write_bytes(content)

    report = _run(env)

    assert _lines(report)
    assert all(line.startswith(f"{INCOMPLETE}cannot read {settings}")
               for line in _lines(report))
    assert "tombstones: green" not in report


def test_wrong_typed_node_does_not_hide_other_registrations(env):
    _register(env, _entry("/hooks/pidash.py"))
    settings = env.cfg / "settings.json"
    settings.write_text(json.dumps({"hooks": {
        "Start": "broken",
        "Stop": [7, {"hooks": [{"type": "command", "command": 5},
                               _hook("/hooks/pidash.py")]}]}}))

    lines = _lines(_run(env))

    assert lines[0] == _high(settings, "/hooks/pidash.py")
    assert lines[1].startswith(f"{INCOMPLETE}cannot read {settings}")


@pytest.mark.parametrize("command, args, high, info", [
    pytest.param("x" * 4079 + " /hooks/pidash.py", (), True, False, id="at limit"),
    pytest.param("x" * 4096 + " /hooks/pidash.py", (), False, True, id="past cut"),
    pytest.param("/hooks/pidash.py " + "x" * 5000, (), True, True, id="before cut"),
    pytest.param('bash -c "python3 /hooks/pidash.py; ' + "x" * 5000 + '"', (),
                 True, True, id="cut in quote"),
    pytest.param("bash", ("-c", "x" * 4096 + " /hooks/pidash.py"),
                 False, True, id="long args element"),
])
def test_command_is_examined_up_to_4096_characters_and_a_longer_one_is_info(
        env, command, args, high, info):
    report = _report_for(env, "/hooks/pidash.py", _hook(command, *args))

    settings = env.cfg / "settings.json"
    lines = _lines(report)
    assert (_high(settings, "/hooks/pidash.py") in lines) is high
    assert any(line.startswith(f"{INCOMPLETE}command too long in {settings} (Stop)")
               for line in lines) is info
    assert len(lines) == high + info


# --- survivors in settings --------------------------------------------------


@pytest.mark.parametrize("pattern, hook, near_miss", [
    ("/hooks/old.py", _hook("python3 /hooks/old.py"), _hook("python3 /hooks/old.pyc")),
    ("/hooks/old.py", _hook("//hooks/./old.py"), _hook("/x/hooks/old.py")),
    ("pidash*", _hook("/opt/bin/pidash-notify --now"), _hook("/opt/pidash/bin/run")),
    ("~/.claude/old.py", _hook('python3 "$HOME/.claude/old.py"'),
     _hook('python3 "$HOME/old.py"')),
    ("${HOME}/.claude/old.py", _hook("python3 ~/.claude/old.py"),
     _hook("python3 ~nobody/.claude/old.py")),
    ("/hooks/old.py", _hook("python3", "-u", "/hooks/old.py"),
     _hook("python3", "-u", "/hooks/older.py")),
    ("$CLAUDE_PROJECT_DIR/old.sh", _hook("${CLAUDE_PROJECT_DIR}/old.sh"),
     _hook("$CLAUDE_CONFIG_DIR/old.sh")),
    ("${CLAUDE_CONFIG_DIR}/old.sh", _hook("$CLAUDE_CONFIG_DIR/old.sh"),
     _hook("$CLAUDE_PROJECT_DIR/old.sh")),
    ("$CLAUDE_PROJECT_DIR/old.sh", _hook('"$CLAUDE_PROJECT_DIR"/old.sh'),
     _hook('"$CLAUDE_PROJECT_DIR"/older.sh')),
    ("pidash*", _hook("pidash-notify --now"), _hook("notify --now")),
])
def test_dangling_registration_is_high_and_a_near_miss_is_green(
        env, pattern, hook, near_miss):
    settings = env.cfg / "settings.json"

    assert _lines(_report_for(env, pattern, near_miss, hook)) == [
        _high(settings, pattern)]
    assert _report_for(env, pattern, near_miss) == GREEN


@pytest.mark.parametrize("variable, folder", [
    ("HOME", "home"), ("CLAUDE_CONFIG_DIR", "cfg"), ("CLAUDE_PROJECT_DIR", "project"),
])
def test_variables_expand_to_the_given_directories(env, variable, folder):
    [survivor] = _touch(getattr(env, folder), "old.sh")
    pattern = f"${variable}/old.sh"

    lines = _lines(_report_for(env, pattern, _hook(f"bash {survivor}")))

    assert lines == [_high(env.cfg / "settings.json", pattern), _medium(survivor)]


@pytest.mark.parametrize("path, template", [
    ("/hooks/pidash.py", "run #now {path}"),
    ("/old tools/hook.py", 'python3 "{path}"'),
    ("/hooks/pidash.py", 'bash -c "python3 {path}; true"'),
    ("/hooks/pidash.py", 'python3 "{path}'),
    ("/old tools/hook.py", "bash -c 'python \"{path}\"'"),
    ("/opt/Old Tools/run", "bash -c 'run --script=\"{path}\"'"),
    ("/hooks/pidash.py", "true&&{path}|tee /x"),
    ("/gone/pidash", "bash -c 'grep -f\"{path}\" input; true'"),
    ("/gone/pidash", "bash -c 'grep -f\"{path}\" input'"),
])
def test_shell_syntax_does_not_hide_a_survivor(env, path, template):
    dead, live = template.format(path=path), template.format(path=f"{path}x")

    assert _lines(_report_for(env, path, _hook(dead))) == [
        _high(env.cfg / "settings.json", path)]
    assert _report_for(env, path, _hook(live)) == GREEN


@pytest.mark.parametrize("hook, flagged", [
    (_hook("/hooks/audit.sh --exclude pidash"), False),
    (_hook("/hooks/x.sh;MODE=pidash"), False),
    (_hook('bash -c "/hooks/x.sh;MODE=pidash"'), False),
    (_hook("bash", "/hooks/x.sh;MODE=pidash"), False),
    (_hook('bash "/hooks/old pidash.sh"'), True),
    (_hook("bash", "/hooks/old pidash.sh"), True),
])
def test_only_a_path_and_never_a_command_line_matches_a_glob(env, hook, flagged):
    report = _report_for(env, "/hooks/*pidash*", hook)

    expected = [_high(env.cfg / "settings.json", "/hooks/*pidash*")]
    assert _lines(report) == (expected if flagged else [])
    assert (report == GREEN) is not flagged


@pytest.mark.parametrize("command, present, absent", [
    ("/hooks/x.sh;MODE=pidash", {"/hooks/x.sh", "MODE=pidash", "pidash"},
     "/hooks/x.sh;MODE=pidash"),
    ('bash -c "/a/y.sh;MODE=lantern"',
     {"bash", "/a/y.sh;MODE=lantern", "/a/y.sh", "MODE=lantern", "lantern"},
     'bash -c "/a/y.sh;MODE=lantern"'),
    ('bash "/hooks/old pidash.sh"', {"bash", "/hooks/old pidash.sh"},
     'bash "/hooks/old pidash.sh"'),
    ('run --opt="/a b/c=d"', {"run", "--opt=/a b/c=d", "/a b/c=d", "d"},
     'run --opt="/a b/c=d"'),
])
def test_candidates_hold_every_word_but_not_the_command_line(command, present, absent):
    candidates = tombstones.command_candidates(command)

    assert present <= candidates
    assert absent not in candidates


@pytest.mark.parametrize("pattern, path, expected", [
    ("/h/*pidash*", "/h/x-pidash.py", True),
    ("/h/*pidash*", "/h/old pidash.sh", True),
    ("/h/*pidash*", "/h/pidash/lib/run.py", True),
    ("/h/*pidash*", "/h/sub/pidash.py", False),
    ("/h/*pidash*", "/x/h/pidash.py", False),
    ("/h/old.py", "/h/old.py", True),
    ("/h/old.py", "/h/old.pyc", False),
    ("/h/old.py", "/h/OLD.py", False),
    ("/h/lib/old.py", "/h/lib", False),
    ("/h/hook[1].py", "/h/hook[1].py", True),
    ("/h/hook[1].py", "/h/hook1.py", True),
    ("/h/hook[1].py", "/h/hook2.py", False),
])
def test_paths_match_segment_by_segment(pattern, path, expected):
    assert tombstones.path_matches(pattern, path) is expected


def test_settings_commands_reads_every_registration_of_each_file_once(env):
    (env.project / ".claude").symlink_to(env.cfg, target_is_directory=True)
    main, local = env.cfg / "settings.json", env.cfg / "settings.local.json"
    main.write_text(json.dumps({
        "statusLine": {"type": "command", "command": "bar"},
        "hooks": {"Stop": [{"hooks": [_hook("one", "a", "b"), _hook("two")]}],
                  "Start": [_hook("flat"), {"hooks": [{"type": "prompt"}]}]}}))
    _settings(local, _hook("three"), event="End")

    commands, findings = tombstones.settings_commands(env.cfg, env.project)

    assert sorted(commands) == sorted([
        (str(main), "Stop", "one", ("a", "b")), (str(main), "Stop", "two", None),
        (str(main), "Start", "flat", None), (str(main), "statusLine", "bar", None),
        (str(local), "End", "three", None)])
    assert findings == []


def test_one_high_per_registration_in_every_settings_file(env):
    _register(env, _entry("/hooks/*pidash*", "/hooks/pidash.py"))
    files = [root / name for root in (env.cfg, env.project / ".claude")
             for name in ("settings.json", "settings.local.json")]
    for path in files:
        _settings(path, _hook("/hooks/pidash.py"))
    files[0].write_text(json.dumps({"statusLine": _hook("/hooks/pidash.py")}))

    lines = _lines(_run(env))

    assert len(lines) == 4
    assert all(any(f"({path})" in line for line in lines) for path in files)
    assert sum("statusLine hook matches" in line for line in lines) == 1


def test_command_text_never_reaches_the_report(env):
    report = _report_for(
        env, "/hooks/pidash.py",
        _hook("API_TOKEN=s3cr3t-one /hooks/pidash.py --key s3cr3t-two"),
        _hook("/hooks/pidash.py", "s3cr3t-three", "x" * 5000))

    assert len([line for line in _lines(report) if "[HIGH]" in line]) == 2
    assert "s3cr3t" not in report
    assert "API_TOKEN" not in report


# --- report and CLI ---------------------------------------------------------


def test_oldest_death_comes_first_across_severities_then_incomplete_checks(env):
    zeta, alpha, oldest, middle = _touch(
        env.hooks, "zeta", "alpha", "oldest", "middle")
    _register(
        env, _entry("relative/x"),
        _entry(zeta, name="zeta", decided_on="2026-11-01"),
        _entry(alpha, name="alpha", decided_on="2026-11-01"),
        _entry(middle, name="middle", decided_on="2026-03-01"),
        _entry(oldest, name="oldest", decided_on="2020-01-01"))
    _settings(env.cfg / "settings.json", _hook(str(middle)))
    (env.cfg / "settings.local.json").write_text("{broken")

    lines = _lines(_run(env))

    assert [re.match(r"- \[(\w+)\] (\w+)", line).groups() for line in lines] == [
        ("MEDIUM", "oldest"), ("HIGH", "middle"), ("MEDIUM", "middle"),
        ("MEDIUM", "alpha"), ("MEDIUM", "zeta"),
        ("MEDIUM", "malformed"), ("INFO", "tombstone")]


@pytest.mark.parametrize("high, medium", [(1, 2), (3, 1)])
def test_report_has_heading_summary_and_steps_that_ask_before_a_change(
        env, high, medium):
    _touch(env.hooks, *[f"pidash{n}" for n in range(medium)])
    report = _report_for(env, f"{env.hooks}/pidash*",
                         *[_hook(f"{env.hooks}/pidash0")] * high)

    body, steps = report.split("## How to proceed")
    [summary] = [line for line in body.splitlines() if line.startswith("Summary:")]
    assert report.startswith("# Tombstones\n")
    assert _counts(summary.upper()) == {"HIGH": high, "MEDIUM": medium}
    assert body.index(summary) > body.index(_lines(report)[-1])
    for phrase in ("settings", "register entry", "ask"):
        assert phrase in steps


@pytest.mark.parametrize("by_flag", [True, False])
@pytest.mark.parametrize("location", [
    "cfg/settings.json", "project/.claude/settings.json"])
def test_main_reads_config_and_project_dirs_from_flags_or_environment(
        env, tmp_path, monkeypatch, capsys, by_flag, location):
    _register(env, _entry("/hooks/pidash.py"))
    settings = _settings(tmp_path / location, _hook("/hooks/pidash.py"))
    args = ["--register", str(env.register)]
    if by_flag:
        monkeypatch.chdir(env.hooks)
        args += ["--config-dir", str(env.cfg), "--project-dir", str(env.project)]
    else:
        monkeypatch.chdir(env.project)
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(env.cfg))

    before = date.today()
    code = tombstones.main(args)
    after = date.today()

    out, err = capsys.readouterr()
    [line] = _lines(out)
    assert (code, err) == (0, "")
    assert line.startswith(tuple(
        f"- [HIGH] pidash: dead since 2026-07-13 ({(day - date(2026, 7, 13)).days} days)"
        for day in (before, after)))
    assert f"({settings})" in line


def test_main_without_flags_reads_the_register_under_home(env, monkeypatch, capsys):
    [survivor] = _touch(env.hooks, "old.py")
    register = env.home / ".local/state/claude-checkup/tombstones.json"
    register.parent.mkdir(parents=True)
    register.write_text(json.dumps([_entry(survivor)]))
    monkeypatch.chdir(env.project)

    code = tombstones.main([])

    out, err = capsys.readouterr()
    [line] = _lines(out)
    assert (code, err) == (0, "")
    assert line.startswith("- [MEDIUM] pidash: dead since 2026-07-13 (")
    assert f"({survivor})" in line


def test_text_that_stdout_cannot_encode_does_not_crash_the_script(env):
    [survivor] = _touch(env.hooks, "old.py")
    _register(env, _entry(survivor, name="pid\u00e4sh"))
    script = Path(__file__).parent / "tombstones.py"

    done = subprocess.run(
        [sys.executable, str(script), "--register", str(env.register),
         "--config-dir", str(env.cfg), "--project-dir", str(env.project)],
        capture_output=True, timeout=60, check=False,
        env={**os.environ, "PYTHONIOENCODING": "ascii"})

    assert done.returncode == 0, done.stderr
    assert b"- [MEDIUM] pid\\xe4sh: dead since 2026-07-13" in done.stdout


# --- shipped example --------------------------------------------------------


def test_example_register_is_json_and_loads_without_malformed_findings():
    assert len(json.loads(EXAMPLE.read_text(encoding="utf-8"))) == 1
    assert tombstones.load_register(EXAMPLE) == ([tombstones.Tombstone(
        "pidash", date(2026, 7, 13), "tracon",
        ("~/.pidash", "~/.claude/hooks/*pidash*"))], [])


def test_pre_cleanup_pidash_tree_flags_six_hooks_and_the_state_directory(env):
    config = env.home / ".claude"
    (env.home / ".pidash").mkdir()
    names = ["set-pidash-attention", "set-pidash-attention", "cleanup-pidash-session",
             "update-pidash-tasks", "sync-pidash-on-agent-return",
             "clear-pidash-attention", "set-attention", "cleanup-session"]
    settings = _settings(config / "settings.json", *[
        _hook(f"python3 ~/.claude/hooks/{name}.py") for name in names])

    report = tombstones.run(EXAMPLE, config, env.project, TODAY)

    assert _lines(report) == (
        [_high(settings, "~/.claude/hooks/*pidash*")] * 6
        + [_medium(env.home / ".pidash")])
