"""Tests for counting and reporting session files that could not be parsed."""

from __future__ import annotations

import errno
import json
import os
import sys
from pathlib import Path

import analyze
import pytest
from test_analyze import _ago_iso, _assistant_tool_use, _user_text, _write_jsonl

GARBAGE = b"\x00\xff\xfe\x80garbage\n"


def _write_valid(path: Path, messages: int = 15, ts: str | None = None) -> None:
    _write_jsonl(path, [_user_text(f"prompt {i}", ts=ts) for i in range(messages)])


def _write_rule_breaking(path: Path) -> None:
    prompts = [_user_text(f"prompt {i}") for i in range(15)]
    grep = _assistant_tool_use("Bash", {"command": "grep -r foo /tmp"}, "tu1")
    _write_jsonl(path, [*prompts, grep])


def _write_bytes(path: Path, content: bytes = GARBAGE) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _expected_finding(count: int, sample: list[Path], projects: list[str]) -> dict:
    return {
        "category": "unparseable_session",
        "classification": "scan_gap",
        "severity": "INFO",
        "title": f"{count} session file(s) could not be parsed; not analyzed",
        "frequency": count,
        "sessions": [p.stem for p in sample],
        "projects": projects,
        "evidence": [
            {
                "session": p.stem,
                "line": 0,
                "snippet": str(p),
                "project": p.parent.name,
            }
            for p in sample
        ],
        "details": {"count": count},
    }


def _gap_findings(result: dict) -> list[dict]:
    return [
        f
        for f in result["findings"]
        if f["category"] == "unparseable_session"
        or f.get("classification") == "scan_gap"
    ]


def _fail_open_for(
    monkeypatch: pytest.MonkeyPatch, target: Path, error: OSError
) -> None:
    real_open = Path.open

    def fake_open(self: Path, *args, **kwargs):
        if self == target:
            raise error
        return real_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", fake_open)


@pytest.mark.parametrize(
    ("project", "stem"), [("proj-a", "garbage"), ("-Users-me-other", "0f3c-broken")]
)
def test_reports_one_garbage_file_among_valid_sessions(
    tmp_path: Path, project: str, stem: str
) -> None:
    projects = tmp_path / "projects"
    _write_rule_breaking(projects / project / "a-valid.jsonl")
    _write_rule_breaking(projects / "zz-clean" / "z-valid.jsonl")
    without_bad = analyze.analyze(tmp_path, projects, days=30)["findings"]
    assert "rule_violation" in {f["category"] for f in without_bad}
    bad = _write_bytes(projects / project / f"{stem}.jsonl")

    result = analyze.analyze(tmp_path, projects, days=30)

    assert result["scanned"]["sessions_unparseable"] == 1
    assert result["scanned"]["sessions_total"] == 2
    assert result["scanned"]["sessions_skipped_short"] == 0
    gaps = _gap_findings(result)
    assert gaps == [_expected_finding(1, [bad], [project])]
    assert [f for f in result["findings"] if f not in gaps] == without_bad


@pytest.mark.parametrize("unparseable", [3, 10, 11, 12])
def test_counts_every_unparseable_file_but_samples_first_ten_in_sorted_order(
    tmp_path: Path, unparseable: int
) -> None:
    projects = tmp_path / "projects"
    # Files 0-1 are in proj-a, 2-9 in proj-b, 10 and up in proj-c. Only proj-c
    # lies past the sample limit, so it must not reach the finding.
    paths = [
        projects
        / ("proj-a" if i < 2 else "proj-b" if i < 10 else "proj-c")
        / f"s{i:02d}.jsonl"
        for i in range(unparseable)
    ]
    for path in reversed(paths):
        _write_bytes(path)

    sessions, skipped, count, sample = analyze.discover_sessions(projects, days=30)

    assert analyze.UNPARSEABLE_SAMPLE == 10
    assert (sessions, skipped, count) == ([], 0, unparseable)
    assert sample == paths[:10]

    result = analyze.analyze(tmp_path, projects, days=30)

    assert result["scanned"]["sessions_unparseable"] == unparseable
    assert _gap_findings(result) == [
        _expected_finding(unparseable, paths[:10], ["proj-a", "proj-b"])
    ]


def test_samples_a_bad_file_that_sorts_after_many_valid_files(tmp_path: Path) -> None:
    for i in range(12):
        _write_valid(tmp_path / "proj" / f"a{i:02d}.jsonl")
    bad = _write_bytes(tmp_path / "proj" / "z-bad.jsonl")

    sessions, skipped, count, sample = analyze.discover_sessions(tmp_path, days=30)

    assert (len(sessions), skipped) == (12, 0)
    assert (count, sample) == (1, [bad])


def test_counts_bad_files_with_the_same_name_in_different_projects(
    tmp_path: Path,
) -> None:
    projects = tmp_path / "projects"
    bad = [_write_bytes(projects / p / "same.jsonl") for p in ("proj-a", "proj-b")]

    assert analyze.discover_sessions(projects, days=30) == ([], 0, 2, bad)

    result = analyze.analyze(tmp_path, projects, days=30)

    assert _gap_findings(result) == [_expected_finding(2, bad, ["proj-a", "proj-b"])]


@pytest.mark.parametrize(
    "content",
    [
        GARBAGE,
        json.dumps(_user_text("valid row")).encode("utf-8") + b"\n\xff\xfe\n",
        b"{not json\n",
        b"[1]\nnull\n",
        b"\n",
    ],
    ids=["binary", "bad-utf8-after-valid-row", "invalid-json", "non-object", "blank"],
)
def test_counts_file_with_content_but_no_parsed_session(
    tmp_path: Path, content: bytes
) -> None:
    bad = _write_bytes(tmp_path / "proj" / "bad.jsonl", content)
    assert analyze.discover_sessions(tmp_path, days=30) == ([], 0, 1, [bad])


def test_counts_directory_and_symlink_loop_in_place_of_a_session_file(
    tmp_path: Path,
) -> None:
    directory = tmp_path / "proj" / "directory.jsonl"
    directory.mkdir(parents=True)
    loop = tmp_path / "proj" / "loop.jsonl"
    loop.symlink_to(loop)

    result = analyze.discover_sessions(tmp_path, days=30)

    assert result == ([], 0, 2, [directory, loop])


def test_counts_garbage_behind_a_symlink_under_the_link_path(tmp_path: Path) -> None:
    target = _write_bytes(tmp_path / "outside.bin")
    link = tmp_path / "proj" / "link.jsonl"
    link.parent.mkdir()
    link.symlink_to(target)

    assert analyze.discover_sessions(tmp_path, days=30) == ([], 0, 1, [link])


@pytest.mark.parametrize("content", [b"", GARBAGE], ids=["empty", "with-content"])
@pytest.mark.parametrize(
    "error",
    [
        PermissionError(13, "Permission denied"),
        OSError(5, "Input/output error"),
        OSError(errno.ESTALE, "Stale file handle"),
        OSError("no errno"),
    ],
    ids=["permission", "io", "stale", "no-errno"],
)
def test_counts_unreadable_file_of_any_size_but_not_readable_empty_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: OSError, content: bytes
) -> None:
    projects = tmp_path / "projects"
    locked = _write_bytes(projects / "proj" / "locked.jsonl", content)
    _write_bytes(projects / "proj" / "empty.jsonl", b"")
    _fail_open_for(monkeypatch, locked, error)

    result = analyze.analyze(tmp_path, projects, days=30)

    assert result["scanned"]["sessions_unparseable"] == 1
    assert _gap_findings(result) == [_expected_finding(1, [locked], ["proj"])]


def test_stays_silent_for_empty_file_and_dangling_symlinks(tmp_path: Path) -> None:
    projects = tmp_path / "projects"
    _write_bytes(projects / "proj" / "empty.jsonl", b"")
    (projects / "proj" / "gone.jsonl").symlink_to(tmp_path / "absent.jsonl")
    # The parent of this target is a regular file, so open raises
    # NotADirectoryError instead of FileNotFoundError.
    regular = _write_bytes(tmp_path / "regular.txt", b"text")
    (projects / "proj" / "not-a-dir.jsonl").symlink_to(regular / "child.jsonl")

    assert analyze.discover_sessions(projects, days=30) == ([], 0, 0, [])

    result = analyze.analyze(tmp_path, projects, days=30)

    assert result["scanned"]["sessions_unparseable"] == 0
    assert _gap_findings(result) == []


@pytest.mark.parametrize("error", [FileNotFoundError, NotADirectoryError])
def test_stays_silent_for_regular_file_that_vanishes_before_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: type[OSError]
) -> None:
    vanished = _write_bytes(tmp_path / "proj" / "a-vanished.jsonl")
    bad = _write_bytes(tmp_path / "proj" / "bad.jsonl")
    _fail_open_for(monkeypatch, vanished, error("vanished"))

    assert analyze.discover_sessions(tmp_path, days=30) == ([], 0, 1, [bad])


@pytest.mark.parametrize("create", [True, False], ids=["empty-dir", "missing-dir"])
def test_reports_zero_when_there_are_no_session_files(
    tmp_path: Path, create: bool
) -> None:
    projects = tmp_path / "projects"
    if create:
        projects.mkdir()

    assert analyze.discover_sessions(projects, days=30) == ([], 0, 0, [])

    result = analyze.analyze(tmp_path, projects, days=30)

    assert result["scanned"]["sessions_unparseable"] == 0
    assert _gap_findings(result) == []


def test_does_not_count_parsed_or_unrelated_files_as_unparseable(
    tmp_path: Path,
) -> None:
    proj = tmp_path / "proj"
    _write_valid(proj / "short-a.jsonl", messages=1)
    _write_valid(proj / "short-b.jsonl", messages=3)
    _write_valid(proj / "old.jsonl", ts=_ago_iso(60))
    _write_valid(proj / "one-bad-line.jsonl")
    with (proj / "one-bad-line.jsonl").open("a", encoding="utf-8") as fh:
        fh.write("{not json\n")
    _write_bytes(proj / "garbage.jsonl.bak")
    bad = _write_bytes(proj / "garbage.jsonl")

    sessions, skipped, count, sample = analyze.discover_sessions(tmp_path, days=30)

    assert [s.session_id for s in sessions] == ["one-bad-line"]
    assert skipped == 2
    assert (count, sample) == (1, [bad])

    sessions, skipped, count, sample = analyze.discover_sessions(
        tmp_path, days=30, min_messages=2
    )

    assert [s.session_id for s in sessions] == ["one-bad-line", "short-b"]
    assert skipped == 1
    assert (count, sample) == (1, [bad])


def test_does_not_count_parsed_file_without_timestamps_as_unparseable(
    tmp_path: Path,
) -> None:
    path = tmp_path / "proj" / "no-timestamps.jsonl"
    entries = [_user_text(f"prompt {i}") for i in range(15)]
    _write_jsonl(
        path,
        [{k: v for k, v in e.items() if k != "timestamp"} for e in entries],
    )
    parsed = analyze.parse_session(path)
    assert parsed is not None
    assert parsed.latest is None

    _, _, count, sample = analyze.discover_sessions(tmp_path, days=30)

    assert (count, sample) == (0, [])


def test_counts_unparseable_file_older_than_the_lookback_window(
    tmp_path: Path,
) -> None:
    bad = _write_bytes(tmp_path / "proj" / "ancient.jsonl")
    os.utime(bad, (0, 0))
    assert analyze.discover_sessions(tmp_path, days=1) == ([], 0, 1, [bad])


def test_main_prints_unparseable_count_and_finding(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    projects = tmp_path / "projects"
    _write_valid(projects / "proj-a" / "valid.jsonl")
    bad = [
        _write_bytes(projects / "proj-a" / "bad.jsonl"),
        _write_bytes(projects / "proj-b" / "worse.jsonl"),
    ]
    monkeypatch.setattr(sys, "argv", ["analyze.py", "--claude-dir", str(tmp_path)])

    assert not analyze.main()

    result = json.loads(capsys.readouterr().out)
    assert result["scanned"]["sessions_unparseable"] == 2
    assert result["scanned"]["sessions_total"] == 1
    assert _gap_findings(result) == [_expected_finding(2, bad, ["proj-a", "proj-b"])]
