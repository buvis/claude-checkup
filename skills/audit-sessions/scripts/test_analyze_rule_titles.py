"""Tests for analyze.py - rule-violation titles name only registered tools."""

from __future__ import annotations

import json
from pathlib import Path

import analyze
from test_analyze import _assistant_tool_use, _write_jsonl


def _bash_session(path: Path, commands: list[str]) -> analyze.SessionData:
    _write_jsonl(
        path,
        [
            _assistant_tool_use("Bash", {"command": cmd}, f"tu_{i}")
            for i, cmd in enumerate(commands)
        ],
    )
    sess = analyze.parse_session(path)
    assert sess is not None
    return sess


def test_grep_and_find_findings_recommend_rg_and_keep_counts(tmp_path: Path) -> None:
    first = _bash_session(
        tmp_path / "proj/first.jsonl",
        ["grep -r foo .", "rg foo", "git grep foo", "find . -name '*.py'"],
    )
    second = _bash_session(
        tmp_path / "proj/second.jsonl",
        ["rg --files", "docker ps | grep web", "find /tmp -type f", "ag bar"],
    )
    third = _bash_session(tmp_path / "proj/third.jsonl", ["find src -type d"])

    findings = analyze.detect_rule_violations([first, second, third])

    text = json.dumps(findings)
    assert "Grep tool" not in text
    assert "Glob tool" not in text
    summary = {f["title"]: (f["frequency"], f["sessions"]) for f in findings}
    assert summary == {
        "Use rg instead of Bash(grep/ag)": (2, ["first", "second"]),
        "Use rg --files instead of Bash(find)": (3, ["first", "second", "third"]),
    }


def test_no_sessions_yield_no_rule_findings() -> None:
    assert analyze.detect_rule_violations([]) == []
