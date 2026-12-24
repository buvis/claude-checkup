"""Tests for parse_session / load_skill_inventory on top of the shared lib helpers."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import analyze
import pytest

ANALYZE_SCRIPT = Path(__file__).resolve().parent / "analyze.py"

# Lines that must be skipped: blank, invalid JSON, and valid JSON that is not an object.
JUNK_LINES = [
    "",
    "   ",
    "{not json",
    '{"type": "user", "message": ',
    "[1]",
    "42",
    '"a string"',
    "null",
    "true",
]


def _user(text: str, ts: object = "2026-03-01T10:00:00Z") -> str:
    return json.dumps(
        {
            "type": "user",
            "message": {"role": "user", "content": text},
            "timestamp": ts,
        }
    )


def _tool_use(tool: str, tool_use_id: str) -> str:
    block = {"type": "tool_use", "id": tool_use_id, "name": tool, "input": {}}
    return json.dumps(
        {
            "type": "assistant",
            "message": {"role": "assistant", "content": [block]},
            "timestamp": "2026-03-01T10:00:00Z",
        }
    )


def _write_lines(path: Path, lines: list[str]) -> Path:
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    return path


def _write_skill(claude_dir: Path, name: str, description_yaml: str) -> None:
    skill_dir = claude_dir / "skills" / name
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: {description_yaml}\n---\n\nBody.\n",
        encoding="utf-8",
    )


def _run_analyze(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["HOME"] = str(cwd)
    return subprocess.run(
        [sys.executable, str(ANALYZE_SCRIPT), *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


@pytest.mark.parametrize("junk", JUNK_LINES)
def test_skips_junk_line_and_keeps_rows_around_it(tmp_path: Path, junk: str) -> None:
    path = _write_lines(
        tmp_path / "s.jsonl", [_user("before junk"), junk, _user("after junk")]
    )
    sess = analyze.parse_session(path)
    assert sess is not None
    assert [(m.text, m.line_no) for m in sess.user_messages] == [
        ("before junk", 1),
        ("after junk", 3),
    ]


def test_line_numbers_count_every_skipped_physical_line(tmp_path: Path) -> None:
    lines = [*JUNK_LINES, _user("first"), "[2]", _tool_use("Read", "t1")]
    lines += ["", "7", _tool_use("Bash", "t2"), "  " + _user("padded") + "  "]
    sess = analyze.parse_session(_write_lines(tmp_path / "s.jsonl", lines))
    assert sess is not None
    assert [(m.text, m.line_no) for m in sess.user_messages] == [
        ("first", 10),
        ("padded", 16),
    ]
    assert [(c.tool, c.line_no) for c in sess.tool_calls] == [
        ("Read", 12),
        ("Bash", 15),
    ]


def test_message_count_is_the_last_usable_line_number(tmp_path: Path) -> None:
    rows = [_user("one"), _tool_use("Read", "t1"), _user("two")]
    clean = analyze.parse_session(_write_lines(tmp_path / "clean.jsonl", rows))
    dirty = analyze.parse_session(
        _write_lines(tmp_path / "dirty.jsonl", [*JUNK_LINES, *rows, *JUNK_LINES])
    )
    assert clean is not None and dirty is not None
    assert clean.message_count == len(rows)
    assert dirty.message_count == len(JUNK_LINES) + len(rows)
    assert (clean.session_id, dirty.session_id) == ("clean", "dirty")


def test_rows_wrapped_in_a_json_array_are_not_usable(tmp_path: Path) -> None:
    path = _write_lines(tmp_path / "s.jsonl", [f"[{_user('wrapped')}]"])
    assert analyze.parse_session(path) is None


@pytest.mark.parametrize(
    "lines",
    [[], ["", "   "], ["{not json", "also not json"], ["[1]", "42", "null"]],
    ids=["empty", "blank", "invalid-json", "non-dict"],
)
def test_returns_none_for_file_without_usable_rows(
    tmp_path: Path, lines: list[str]
) -> None:
    assert analyze.parse_session(_write_lines(tmp_path / "s.jsonl", lines)) is None


def test_returns_none_for_missing_path(tmp_path: Path) -> None:
    assert analyze.parse_session(tmp_path / "absent.jsonl") is None


def test_returns_none_for_directory(tmp_path: Path) -> None:
    directory = tmp_path / "dir.jsonl"
    directory.mkdir()
    assert analyze.parse_session(directory) is None


def test_returns_none_for_invalid_utf8_even_after_a_valid_row(tmp_path: Path) -> None:
    path = tmp_path / "s.jsonl"
    path.write_bytes(_user("valid").encode("utf-8") + b"\n\xff\xfe\x80\n")
    assert analyze.parse_session(path) is None


@pytest.mark.parametrize("day", [1, 17])
def test_z_suffix_timestamps_set_earliest_and_latest(tmp_path: Path, day: int) -> None:
    lines = [
        _user("bad head", ts="not-a-date"),
        _user("a", ts=f"2026-03-{day:02d}T08:15:00Z"),
        _user("b", ts=f"2026-03-{day:02d}T09:00:00Z"),
        _user("c", ts=f"2026-04-{day:02d}T23:45:30Z"),
        _user("bad month", ts="2026-13-45T99:00:00Z"),
        _user("number", ts=12345),
        _user("bad tail", ts="zzzZ"),
    ]
    sess = analyze.parse_session(_write_lines(tmp_path / "s.jsonl", lines))
    assert sess is not None
    assert sess.earliest == datetime(2026, 3, day, 8, 15, tzinfo=timezone.utc)
    assert sess.latest == datetime(2026, 4, day, 23, 45, 30, tzinfo=timezone.utc)
    assert len(sess.user_messages) == 7


def test_only_garbage_timestamps_leave_earliest_and_latest_unset(
    tmp_path: Path,
) -> None:
    lines = [_user("a", ts="yesterday"), _user("b", ts="")]
    sess = analyze.parse_session(_write_lines(tmp_path / "s.jsonl", lines))
    assert sess is not None
    assert (sess.earliest, sess.latest) == (None, None)


def test_help_works_from_another_cwd_without_pythonpath(tmp_path: Path) -> None:
    proc = _run_analyze(["--help"], tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "--claude-dir" in proc.stdout


def test_full_run_on_empty_projects_prints_json(tmp_path: Path) -> None:
    claude_dir = tmp_path / "claude"
    (claude_dir / "projects").mkdir(parents=True)
    _write_skill(claude_dir, "only-in-this-dir", '"Does a thing."')
    cwd = tmp_path / "elsewhere"
    cwd.mkdir()
    proc = _run_analyze(["--claude-dir", str(claude_dir)], cwd)
    assert proc.returncode == 0, proc.stderr
    result = json.loads(proc.stdout)
    assert result["scanned"]["sessions_total"] == 0
    assert "only-in-this-dir" in result["skill_usage"]["never_invoked"]


def test_inventory_reads_quoted_and_block_descriptions(tmp_path: Path) -> None:
    _write_skill(
        tmp_path, "single-q", "'Use when \"alpha task\" or \"beta task\" comes up.'"
    )
    _write_skill(tmp_path, "double-q", '"Reviews: the things."')
    _write_skill(
        tmp_path,
        "block",
        '>-\n  Use when "gamma task"\n  or "delta task" is asked.',
    )
    inv = analyze.load_skill_inventory(tmp_path)
    assert set(inv) == {"single-q", "double-q", "block"}
    assert inv["single-q"].description == (
        'Use when "alpha task" or "beta task" comes up.'
    )
    assert inv["double-q"].description == "Reviews: the things."
    assert inv["block"].description == (
        'Use when "gamma task" or "delta task" is asked.'
    )
    assert set(inv["single-q"].triggers) == {"alpha task", "beta task"}
    assert set(inv["block"].triggers) == {"gamma task", "delta task"}
    assert not inv["double-q"].triggers


def test_inventory_is_empty_without_skills(tmp_path: Path) -> None:
    assert analyze.load_skill_inventory(tmp_path) == {}
