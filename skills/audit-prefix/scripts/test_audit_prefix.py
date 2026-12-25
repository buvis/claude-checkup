"""Tests for audit_prefix.main(): transcript parse, history, thresholds, columns, CLI."""

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

import audit_prefix

real_run_probe = audit_prefix.run_probe  # captured before the fixture replaces it


@pytest.fixture(autouse=True)
def config(tmp_path, monkeypatch):
    """Isolated HOME and config dir; the live probe is never run."""
    cfg = tmp_path / "home" / ".claude"
    cfg.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(cfg))

    def _no_live_probe(project):
        raise AssertionError("run_probe must not be called here")

    monkeypatch.setattr(audit_prefix, "run_probe", _no_live_probe)
    return cfg


@pytest.fixture
def history(tmp_path):
    return tmp_path / "state" / "nested" / "history.jsonl"


def _encoded(project: Path) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", str(project))


def _assistant(tokens: int) -> dict:
    usage = {
        "input_tokens": 7,
        "cache_read_input_tokens": 1000,
        "cache_creation_input_tokens": tokens - 1007,
        "output_tokens": 999,
    }
    return {"type": "assistant", "message": {"usage": usage}}


def _write(path: Path, *lines: dict, mtime: int | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


def _transcript(config, project, tokens, name="s.jsonl", mtime=1_700_000_000):
    path = config / "projects" / _encoded(project) / name
    user = {"type": "user", "message": {"content": "hi"}}
    return _write(path, user, _assistant(tokens), mtime=mtime)


def _rows(history: Path) -> list[dict]:
    return [json.loads(line) for line in history.read_text().splitlines()]


def _run(capsys, history, *extra):
    """Run a skip-probe audit in JSON mode; return the parsed stdout object."""
    args = ["--skip-probe", "--json-only", "--history", str(history), *extra]
    assert audit_prefix.main(args) == 0
    return json.loads(capsys.readouterr().out)


def _seed_previous(capsys, history, config, project, *previous):
    """Append one history row per (tokens, date), using the tool's own project key."""
    _transcript(config, project, 2000)
    scratch = history.parent / "scratch.jsonl"
    _run(capsys, scratch, "--project", str(project))
    template = _rows(scratch)[-1]
    history.parent.mkdir(parents=True, exist_ok=True)
    with history.open("a") as handle:
        for tokens, date in previous:
            row = {**template, "tokens": tokens, "ts": f"{date}T12:00:00+00:00"}
            handle.write(json.dumps(row) + "\n")


def _severities(report: dict) -> list[str]:
    return sorted(f["severity"] for f in report["findings"])


@pytest.mark.parametrize("tokens", [12345, 23456])
def test_sums_three_usage_fields_of_first_assistant_message(
        config, history, capsys, tokens):
    path = config / "projects" / _encoded(config) / "s.jsonl"
    _write(path, {"type": "user"}, _assistant(tokens), {"type": "user"},
           _assistant(tokens + 5000))

    report = _run(capsys, history)

    assert report["audit"] == "prefix"
    assert report["tokens"] == tokens
    assert report["budget"] == 50000
    assert report["previous"] is None
    assert "less controlled" in report["note"].lower()


def test_reads_newest_transcript_by_mtime_not_by_name(config, history, capsys):
    _transcript(config, config, 11000, name="a.jsonl", mtime=1_600_000_000)
    _transcript(config, config, 22000, name="m.jsonl", mtime=1_800_000_000)
    _transcript(config, config, 33000, name="z.jsonl", mtime=1_700_000_000)

    assert _run(capsys, history)["tokens"] == 22000


def test_never_uses_another_projects_transcript(config, history, tmp_path, capsys):
    project = tmp_path / "work" / "my_app.v2"
    near_miss = tmp_path / "work" / "my_app.v2-old"
    _transcript(config, project, 14000, mtime=1_600_000_000)
    _transcript(config, near_miss, 90000, mtime=1_800_000_000)
    _transcript(config, config, 80000, mtime=1_800_000_000)

    report = _run(capsys, history, "--project", str(project))

    assert report["tokens"] == 14000


def test_first_run_for_a_project_gives_one_info_baseline(
        config, history, tmp_path, capsys):
    app, other = tmp_path / "app", tmp_path / "app-two"
    _seed_previous(capsys, history, config, other, (1000, "2026-01-02"))
    _transcript(config, app, 46000)

    report = _run(capsys, history, "--project", str(app))

    assert report["previous"] is None
    assert _severities(report) == ["INFO"]


@pytest.mark.parametrize("budget, tokens, over", [
    (None, 50000, False), (None, 60000, True),
    (30000, 30000, False), (30000, 30001, True),
])
def test_first_run_gives_only_info_that_mentions_exceeding_when_over_budget(
        config, history, capsys, budget, tokens, over):
    _transcript(config, config, tokens)
    extra = [] if budget is None else ["--budget", str(budget)]

    report = _run(capsys, history, *extra)

    [finding] = report["findings"]
    assert finding["severity"] == "INFO"
    said = f"{finding['title']} {finding['fix']}".lower()
    assert ("exceed" in said) is over


@pytest.mark.parametrize("budget, tokens, over", [
    (None, 50000, False), (None, 50001, True),
    (30000, 30000, False), (30000, 30001, True),
])
def test_budget_finding_fires_only_above_budget(
        config, history, capsys, budget, tokens, over):
    _seed_previous(capsys, history, config, config, (tokens, "2026-01-02"))
    _transcript(config, config, tokens)
    extra = [] if budget is None else ["--budget", str(budget)]

    report = _run(capsys, history, *extra)

    limit = budget or 50000
    assert report["budget"] == limit
    assert _rows(history)[-1]["budget"] == limit
    if not over:
        assert report["findings"] == []
        return
    [finding] = report["findings"]
    assert finding["severity"] == "MEDIUM"
    assert finding["title"] == f"boot prefix {tokens} exceeds budget {limit}"
    assert "--budget" in finding["fix"]


@pytest.mark.parametrize("previous, tokens, date, percent", [
    (40000, 46000, "2026-03-07", 15), (20000, 25000, "2025-11-30", 25),
])
def test_creep_over_ten_percent_is_low_without_budget_finding(
        config, history, capsys, previous, tokens, date, percent):
    _seed_previous(capsys, history, config, config, (previous, date))
    _transcript(config, config, tokens)

    report = _run(capsys, history)

    assert report["previous"] == previous
    [finding] = report["findings"]
    assert finding["severity"] == "LOW"
    assert finding["title"] == f"prefix creep +{percent}% since {date}"


@pytest.mark.parametrize("tokens", [44000, 40000, 30000])
def test_growth_of_ten_percent_or_less_is_not_creep(config, history, capsys, tokens):
    _seed_previous(capsys, history, config, config, (40000, "2026-03-07"))
    _transcript(config, config, tokens)

    assert _run(capsys, history)["findings"] == []


def test_previous_is_last_row_of_the_same_project(config, history, tmp_path, capsys):
    app, other = tmp_path / "app", tmp_path / "app-two"
    _seed_previous(capsys, history, config, app,
                   (10000, "2026-01-01"), (40000, "2026-02-02"))
    _seed_previous(capsys, history, config, other, (5000, "2026-04-04"))
    _transcript(config, app, 46000)

    report = _run(capsys, history, "--project", str(app))

    assert report["previous"] == 40000
    assert [f["title"] for f in report["findings"]] == [
        "prefix creep +15% since 2026-02-02"]


def test_appends_rows_and_keeps_earlier_ones(config, history, tmp_path, capsys):
    app, other = tmp_path / "app", tmp_path / "other"
    _transcript(config, app, 12000)
    _transcript(config, other, 23000)

    _run(capsys, history, "--project", str(app))
    first = history.read_text()
    _run(capsys, history, "--project", str(other), "--budget", "70000")

    assert history.read_text().startswith(first)
    one, two = _rows(history)
    assert set(one) == {"ts", "project", "tokens", "budget", "mode"}
    assert (one["tokens"], one["budget"], one["mode"]) == (12000, 50000, "skip-probe")
    assert (two["tokens"], two["budget"], two["mode"]) == (23000, 70000, "skip-probe")
    assert one["project"] != two["project"]
    assert datetime.fromisoformat(one["ts"].replace("Z", "+00:00")).year >= 2026


@pytest.mark.parametrize("subdir, tokens", [(None, 15000), ("work/app", 26000)])
def test_probe_mode_parses_the_transcript_the_probe_returns(
        config, history, tmp_path, monkeypatch, capsys, subdir, tokens):
    project = config if subdir is None else tmp_path / subdir
    fresh = _write(tmp_path / "fixtures" / "fresh.jsonl", _assistant(tokens))
    _transcript(config, project, 99000, mtime=1_900_000_000)
    probed = []
    monkeypatch.setattr(
        audit_prefix, "run_probe", lambda p: probed.append(p) or fresh)
    extra = [] if subdir is None else ["--project", str(project)]

    code = audit_prefix.main(["--json-only", "--history", str(history), *extra])

    report = json.loads(capsys.readouterr().out)
    assert code == 0
    assert probed == [project]
    assert report["tokens"] == tokens
    assert "api call" in report["note"].lower()
    assert "less controlled" not in report["note"].lower()
    assert [(r["tokens"], r["mode"]) for r in _rows(history)] == [(tokens, "probe")]


def test_probe_under_budget_on_later_run_has_no_findings(
        config, history, tmp_path, monkeypatch, capsys):
    _seed_previous(capsys, history, config, config, (20000, "2026-01-02"))
    fresh = _write(tmp_path / "fresh.jsonl", _assistant(21000))
    monkeypatch.setattr(audit_prefix, "run_probe", lambda p: fresh)

    assert audit_prefix.main(["--json-only", "--history", str(history)]) == 0

    report = json.loads(capsys.readouterr().out)
    assert (report["tokens"], report["previous"]) == (21000, 20000)
    assert report["findings"] == []
    assert [r["tokens"] for r in _rows(history)] == [20000, 21000]


@pytest.mark.parametrize("message", ["probe timed out", "claude not found"])
def test_probe_failure_reports_on_stderr_and_records_nothing(
        config, history, monkeypatch, capsys, message):
    _transcript(config, config, 12000)  # must not be used as a fallback

    def _fail(project):
        raise audit_prefix.ProbeError(message)

    monkeypatch.setattr(audit_prefix, "run_probe", _fail)

    code = audit_prefix.main(["--json-only", "--history", str(history)])

    out, err = capsys.readouterr()
    assert code == 1
    assert message in err
    assert out == ""
    assert not history.exists()


@pytest.mark.parametrize("content", [
    None,
    "",
    "not json at all\n",
    '{"type": "user", "message": {"content": "hi"}}\n',
    '{"type": "assistant", "message": {"content": "no usage"}}\n',
])
def test_missing_or_unparseable_usage_fails_without_history_row(
        config, history, capsys, content):
    if content is not None:
        path = config / "projects" / _encoded(config) / "s.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text(content)
    earlier = '{"project": "x", "tokens": 1}\n'
    history.parent.mkdir(parents=True)
    history.write_text(earlier)

    code = audit_prefix.main(
        ["--skip-probe", "--json-only", "--history", str(history)])

    out, err = capsys.readouterr()
    assert code == 1
    assert err.strip()
    assert out == ""
    assert history.read_text() == earlier


def _sized(path: Path, size: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x" * size)


def test_columns_are_zero_for_an_empty_config(config, history, capsys):
    _transcript(config, config, 12000)

    assert _run(capsys, history)["columns"] == {
        "rules_bytes": 0, "memory_bytes": 0, "skill_count": 0, "plugin_count": 0}


def test_columns_measure_only_the_listed_config_files(
        config, history, tmp_path, capsys):
    app = tmp_path / "app"
    _transcript(config, app, 12000)
    _sized(config / "CLAUDE.md", 100)
    _sized(config / "AGENTS.md", 20)
    _sized(config / "rules" / "a.md", 3)
    _sized(config / "rules" / "b.md", 4000)
    for ignored in ("rules/notes.txt", "rules/sub/c.md", "CLAUDE.md.bak", "README.md"):
        _sized(config / ignored, 50000)
    _sized(config / "projects" / _encoded(app) / "memory" / "MEMORY.md", 77)
    _sized(config / "projects" / _encoded(app) / "memory" / "other.md", 500)
    _sized(config / "projects" / _encoded(config) / "memory" / "MEMORY.md", 900)
    for skill in ("one", "two", "three"):
        _sized(config / "skills" / skill / "SKILL.md", 1)
    _sized(config / "skills" / "stray.md", 1)
    (config / "settings.json").write_text(json.dumps(
        {"enabledPlugins": {"a@m": True, "b@m": False, "c@m": True}, "other": True}))

    report = _run(capsys, history, "--project", str(app))

    assert report["columns"] == {
        "rules_bytes": 4123, "memory_bytes": 77, "skill_count": 3, "plugin_count": 2}


@pytest.mark.parametrize("previous, current, rules, memory", [
    (31313, 32323, 4177, 613), (27272, 28282, 5099, 877),
])
def test_text_report_labels_estimates_and_shows_current_and_previous(
        config, history, capsys, previous, current, rules, memory):
    _seed_previous(capsys, history, config, config, (previous, "2026-01-02"))
    _transcript(config, config, current)
    _sized(config / "CLAUDE.md", rules)
    _sized(config / "projects" / _encoded(config) / "memory" / "MEMORY.md", memory)

    code = audit_prefix.main(["--skip-probe", "--history", str(history)])

    text = capsys.readouterr().out.replace(",", "")
    assert code == 0
    assert "estimate" in text.lower()
    for number in (current, previous, rules, memory):
        assert str(number) in text


def test_default_history_lives_under_home_local_state(config, tmp_path):
    _transcript(config, config, 18000)
    script = Path(__file__).parent / "audit_prefix.py"

    done = subprocess.run(
        [sys.executable, str(script), "--skip-probe", "--json-only"],
        capture_output=True, text=True, timeout=60, check=False)

    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["tokens"] == 18000
    default = (tmp_path / "home" / ".local" / "state" / "claude-checkup"
               / "prefix-history.jsonl")
    assert [r["tokens"] for r in _rows(default)] == [18000]


def _usage_line(usage) -> dict:
    return {"type": "assistant", "message": {"usage": usage}}


@pytest.mark.parametrize("first", [
    {"type": "assistant", "message": {"content": "no usage"}},
    _usage_line({"output_tokens": 5}),
    _usage_line({"input_tokens": 0, "cache_read_input_tokens": 0}),
    _usage_line({"input_tokens": None, "cache_read_input_tokens": 10}),
    _usage_line({"input_tokens": "7", "cache_read_input_tokens": 10}),
    _usage_line({"input_tokens": True, "cache_read_input_tokens": 1000}),
    _usage_line({"input_tokens": 10, "cache_creation_input_tokens": False}),
    _usage_line({"input_tokens": -5, "cache_read_input_tokens": 1000}),
    _usage_line({"input_tokens": 1000, "cache_creation_input_tokens": -1}),
    _usage_line({"input_tokens": 7.5, "cache_read_input_tokens": 1000}),
])
def test_bad_first_assistant_usage_fails_even_if_a_later_one_is_good(
        config, history, capsys, first):
    path = config / "projects" / _encoded(config) / "s.jsonl"
    _write(path, first, _assistant(12000))

    code = audit_prefix.main(
        ["--skip-probe", "--json-only", "--history", str(history)])

    out, err = capsys.readouterr()
    assert code == 1
    assert err.strip()
    assert out == ""
    assert not history.exists()


def test_zero_previous_in_old_history_is_not_creep(config, history, capsys):
    _seed_previous(capsys, history, config, config, (0, "2026-01-02"))
    _transcript(config, config, 12000)

    assert _run(capsys, history)["findings"] == []


def test_line_separator_inside_a_json_string_does_not_split_the_line(
        config, history, capsys):
    line = _assistant(13000)
    line["message"]["content"] = "a\u2028b"
    path = config / "projects" / _encoded(config) / "s.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(line, ensure_ascii=False) + "\n", encoding="utf-8")

    assert _run(capsys, history)["tokens"] == 13000


def test_dot_dot_in_project_is_normalized(config, history, tmp_path, capsys):
    app = tmp_path / "app"
    _transcript(config, app, 14000)

    report = _run(capsys, history, "--project", f"{tmp_path}/other/../app")

    assert report["tokens"] == 14000
    assert _rows(history)[-1]["project"] == str(app)


def test_plugin_count_counts_only_values_that_are_exactly_true(
        config, history, capsys):
    _transcript(config, config, 12000)
    (config / "settings.json").write_text(json.dumps(
        {"enabledPlugins": {"a": True, "b": "false", "c": 1, "d": ["x"]}}))

    assert _run(capsys, history)["columns"]["plugin_count"] == 1


@pytest.mark.parametrize("content, count, warns", [
    ("{not json", 0, True),
    ("[]", 0, True),
    ('{"enabledPlugins": null}', 0, True),
    ('{"enabledPlugins": []}', 0, True),
    ('{"enabledPlugins": {}}', 0, False),
    ('{"enabledPlugins": {"a@m": true, "b@m": true}}', 2, False),
])
def test_unusable_settings_json_warns_with_its_path_and_still_records(
        config, history, capsys, content, count, warns):
    _transcript(config, config, 12000)
    settings = config / "settings.json"
    settings.write_text(content)

    code = audit_prefix.main(
        ["--skip-probe", "--json-only", "--history", str(history)])

    out, err = capsys.readouterr()
    assert code == 0
    assert json.loads(out)["columns"]["plugin_count"] == count
    assert [r["tokens"] for r in _rows(history)] == [12000]
    assert (str(settings) in err) is warns


def _fail_subprocess(monkeypatch, stdout: bytes, stderr: bytes) -> list[dict]:
    """Make subprocess.run exit non-zero; return the kwargs of each call."""
    calls = []

    def _run_fails(cmd, *args, **kwargs):
        calls.append(kwargs)
        raise subprocess.CalledProcessError(1, cmd, output=stdout, stderr=stderr)

    monkeypatch.setattr(subprocess, "run", _run_fails)
    return calls


@pytest.mark.parametrize("stdout, stderr, expected, absent", [
    (b"out-noise", b"auth token expired", "auth token expired", "out-noise"),
    (b"out-noise", b"x" * 100_000 + b"LAST-ERR-LINE", "LAST-ERR-LINE", "out-noise"),
    (b"quota exhausted", b"", "quota exhausted", None),
    (b"y" * 100_000 + b"LAST-OUT-LINE", b"", "LAST-OUT-LINE", None),
])
def test_probe_error_carries_a_bounded_tail_of_the_claude_output(
        config, monkeypatch, stdout, stderr, expected, absent):
    _fail_subprocess(monkeypatch, stdout, stderr)

    with pytest.raises(audit_prefix.ProbeError) as caught:
        real_run_probe(config)

    message = str(caught.value)
    assert expected in message
    assert len(message) < 5000
    if absent:
        assert absent not in message


def test_probe_gives_claude_no_stdin(config, monkeypatch):
    calls = _fail_subprocess(monkeypatch, b"", b"boom")

    with pytest.raises(audit_prefix.ProbeError):
        real_run_probe(config)

    assert calls
    assert all(kw.get("stdin") == subprocess.DEVNULL for kw in calls)


def test_zero_usage_counts_are_accepted_when_the_total_is_positive(
        config, history, capsys):
    path = config / "projects" / _encoded(config) / "s.jsonl"
    _write(path, _usage_line({"input_tokens": 0, "cache_read_input_tokens": 10,
                              "cache_creation_input_tokens": 0}))

    assert _run(capsys, history)["tokens"] == 10


BROKEN_ROWS = [
    ("tokens", None), ("ts", None), ("tokens", "99"), ("tokens", True),
    ("ts", 1_700_000_000),
]


def _broken_row(capsys, history, config, field, value) -> str:
    """A row for the default project with one field removed (None) or replaced."""
    template = history.parent / "template.jsonl"
    _seed_previous(capsys, template, config, config, (10000, "2026-05-05"))
    row = _rows(template)[-1]
    if value is None:
        del row[field]
    else:
        row[field] = value
    return json.dumps(row) + "\n"


@pytest.mark.parametrize("field, value", BROKEN_ROWS)
def test_invalid_history_row_is_skipped_for_the_newest_valid_one(
        config, history, capsys, field, value):
    _seed_previous(capsys, history, config, config,
                   (20000, "2026-01-01"), (40000, "2026-02-02"))
    broken = _broken_row(capsys, history, config, field, value)
    with history.open("a") as handle:
        handle.write(broken)
    before = history.read_text()
    _transcript(config, config, 46000)

    report = _run(capsys, history)

    assert report["previous"] == 40000
    assert [f["title"] for f in report["findings"]] == [
        "prefix creep +15% since 2026-02-02"]
    assert history.read_text().startswith(before)
    assert len(_rows(history)) == 4


@pytest.mark.parametrize("field, value", BROKEN_ROWS)
def test_only_invalid_history_rows_give_a_baseline(
        config, history, capsys, field, value):
    broken = _broken_row(capsys, history, config, field, value)
    history.write_text(broken)
    _transcript(config, config, 46000)

    report = _run(capsys, history)

    assert report["previous"] is None
    assert _severities(report) == ["INFO"]
    assert len(_rows(history)) == 2


def test_history_reader_ignores_malformed_lines(config, history, capsys):
    _seed_previous(capsys, history, config, config, (40000, "2026-02-02"))
    with history.open("a") as handle:
        handle.write('not json\n\n{"project": \n')
    _transcript(config, config, 41000)

    assert _run(capsys, history)["previous"] == 40000


@pytest.mark.parametrize("old", [
    ['{"project": "x", "tokens": 1}'],
    ['{"project": "a", "tokens": 2}', '{"project": "b", "tok'],
    [],
])
def test_new_history_row_starts_on_its_own_line(config, history, capsys, old):
    history.parent.mkdir(parents=True)
    history.write_text("\n".join(old))  # no trailing newline
    _transcript(config, config, 12000)

    _run(capsys, history)

    lines = history.read_text().splitlines()
    assert lines[:-1] == old
    assert json.loads(lines[-1])["tokens"] == 12000


def _memory(config, project, size):
    _sized(config / "projects" / _encoded(project) / "memory" / "MEMORY.md", size)


@pytest.mark.parametrize("tokens, size", [(14000, 77), (27000, 131)])
def test_symlinked_project_uses_the_resolved_path(
        config, history, tmp_path, capsys, tokens, size):
    real, link = tmp_path / "real-app", tmp_path / "link"
    real.mkdir()
    link.symlink_to(real, target_is_directory=True)
    _transcript(config, real, tokens)
    _transcript(config, link, 90000, mtime=1_900_000_000)
    _memory(config, real, size)
    _memory(config, link, 500)

    report = _run(capsys, history, "--project", str(link))

    assert report["tokens"] == tokens
    assert report["columns"]["memory_bytes"] == size


@pytest.mark.parametrize("tokens, size", [(16000, 88), (29000, 143)])
def test_symlinked_config_dir_as_default_project_uses_the_resolved_path(
        config, history, tmp_path, monkeypatch, capsys, tokens, size):
    link = tmp_path / "cfg-link"
    link.symlink_to(config, target_is_directory=True)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(link))
    _transcript(config, config, tokens)
    _transcript(config, link, 90000, mtime=1_900_000_000)
    _memory(config, config, size)
    _memory(config, link, 500)

    report = _run(capsys, history)

    assert report["tokens"] == tokens
    assert report["columns"]["memory_bytes"] == size


def _raw_transcript(config, *lines: str) -> None:
    path = config / "projects" / _encoded(config) / "s.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(line + "\n" for line in lines))


@pytest.mark.parametrize("before", [
    ["not json at all"],
    ['{"type": "user"}', '{"type": "assistant", "mess'],
    ["", '{"type": "user"', '{"type": "user"}'],
])
def test_malformed_line_before_first_assistant_fails_without_history_row(
        config, history, capsys, before):
    _raw_transcript(config, *before, json.dumps(_assistant(12000)))

    code = audit_prefix.main(
        ["--skip-probe", "--json-only", "--history", str(history)])

    out, err = capsys.readouterr()
    assert code == 1
    assert err.strip()
    assert out == ""
    assert not history.exists()


@pytest.mark.parametrize("tokens", [12000, 34000])
def test_blank_lines_and_malformed_lines_after_first_assistant_are_ignored(
        config, history, capsys, tokens):
    _raw_transcript(config, "", "   ", '{"type": "user"}',
                    json.dumps(_assistant(tokens)), "garbage",
                    json.dumps(_assistant(99000)), '{"type": ')

    assert _run(capsys, history)["tokens"] == tokens
