"""Tests for audit_spend findings, skipped input, error exits, report and CLI flags."""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pytest
from test_spend_fixtures import (
    FABLE,
    HAIKU,
    OPUS,
    SONNET,
    Sandbox,
    row,
    usage,
)

PREFIX_TITLE = "boot prefix median"
SESSION_TITLE = "single session holds"
TIER_TITLE = "top-tier models carry"
REPORT_DIR = Path("docs/dev/project-management/audit-results")


def _matching(result: dict, start: str) -> list:
    return [f for f in result["findings"] if f["title"].startswith(start)]


def _assert_error(box: Sandbox, code: int, out: str, err: str) -> None:
    assert code == 1
    assert out == ""
    assert err.startswith("audit-spend: ")
    assert len(err.strip()) > len("audit-spend:")
    assert box.reports() == []


@pytest.mark.parametrize(("median", "fires"), [(50_000, False), (50_001, True), (72_345, True)])
def test_boot_prefix_finding_fires_only_above_the_budget(
    box: Sandbox, median: int, fires: bool
) -> None:
    for n, context in enumerate([10, median, 900_000]):
        box.write("-p", f"s{n}.jsonl", [row(f"m{n}", usage(inp=context - 3, read=2, write=1))])

    found = _matching(box.scan("--json-only"), PREFIX_TITLE)

    expected = [f"boot prefix median {median} exceeds budget 50000"] if fires else []
    assert [f["title"] for f in found] == expected
    for finding in found:
        assert finding["severity"] == "MEDIUM"
        assert finding["audit"] == "spend"
        assert "prefix" in finding["fix"].lower()


@pytest.mark.parametrize(("budget", "fires"), [(30_000, True), (60_000, False)])
def test_budget_prefix_flag_replaces_the_budget(box: Sandbox, budget: int, fires: bool) -> None:
    box.write("-p", "s.jsonl", [row("m", usage(inp=55_000))])

    found = _matching(box.scan("--json-only", "--budget-prefix", str(budget)), PREFIX_TITLE)

    expected = [f"boot prefix median 55000 exceeds budget {budget}"] if fires else []
    assert [f["title"] for f in found] == expected


@pytest.mark.parametrize(("sessions", "share"), [(20, None), (19, "5.3")])
def test_single_session_finding_fires_only_above_five_percent(
    box: Sandbox, sessions: int, share: str | None
) -> None:
    box.spread(sessions)

    found = _matching(box.scan("--json-only"), SESSION_TITLE)

    expected = [f"single session holds {share}% (>5%) of window spend"] if share else []
    assert [f["title"] for f in found] == expected


def test_single_session_finding_names_only_the_largest_session(box: Sandbox) -> None:
    box.write("-p", "small.jsonl", [row("a", usage(inp=3000))])
    box.write("-p", "large.jsonl", [row("b", usage(inp=5000))])

    [finding] = _matching(box.scan("--json-only"), SESSION_TITLE)

    assert finding["title"] == "single session holds 62.5% (>5%) of window spend"
    assert finding["severity"] == "LOW"
    assert finding["audit"] == "spend"
    assert "hand" in finding["fix"].lower()


@pytest.mark.parametrize(
    ("models", "share"),
    [
        ([OPUS, OPUS, OPUS, SONNET, HAIKU], None),
        ([SONNET, SONNET, SONNET, SONNET, HAIKU], None),
        ([OPUS, OPUS, FABLE, FABLE, SONNET], "80.0"),
        ([FABLE, FABLE, SONNET], "66.7"),
    ],
)
def test_tiering_finding_fires_only_above_sixty_percent_of_turns(
    box: Sandbox, models: list, share: str | None
) -> None:
    turns = [row(f"m{n}", usage(inp=10), model) for n, model in enumerate(models)]
    box.write("-p", "s.jsonl", turns)

    found = _matching(box.scan("--json-only"), TIER_TITLE)

    title = f"top-tier models carry {share}% (>60%) of turns - tiering gap"
    assert [f["title"] for f in found] == ([title] if share else [])
    for finding in found:
        assert finding["severity"] == "LOW"
        assert "tier" in finding["fix"].lower()


def test_findings_are_sorted_shaped_and_summarised_by_severity(box: Sandbox) -> None:
    box.write("-p", "s.jsonl", [row("m", usage(inp=80_000), OPUS), "{broken"])

    result = box.scan("--json-only")

    assert [f["severity"] for f in result["findings"]] == ["MEDIUM", "LOW", "LOW", "INFO"]
    for finding in result["findings"]:
        assert set(finding) == {"severity", "title", "fix", "file", "line", "audit"}
        assert finding["audit"] == "spend"
    assert result["summary"] == {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 1, "LOW": 2, "INFO": 1}


def test_clean_window_has_no_findings_and_says_so_in_the_report(box: Sandbox) -> None:
    box.spread(20)

    result = box.scan()

    assert result["findings"] == []
    assert set(result["summary"].values()) == {0}
    [report] = box.reports()
    assert "Spend audit: clean." in report.read_text()


def test_skipped_input_is_counted_and_reported_as_info(box: Sandbox) -> None:
    box.spread(20)
    broken = ["{broken"] * 4 + ["[1, 2]", "7", '"text"']
    no_stamp = row("no-stamp", usage(inp=1))
    del no_stamp["timestamp"]
    bad_stamp = row("bad-stamp", usage(inp=1))
    bad_stamp["timestamp"] = "yesterday"
    short = usage(inp=1)
    del short["output_tokens"]
    bad_usage = [None, "lots", short, usage(inp=-1), usage(out=1.5), usage(read="5")]
    invalid = [row(f"bad-{n}", tokens) for n, tokens in enumerate(bad_usage)]
    no_usage = row("no-usage", usage())
    del no_usage["message"]["usage"]
    ignored = ["", {"type": "user", "message": {"usage": usage(inp=10**9)}}]
    rows = [*broken, no_stamp, bad_stamp, no_usage, *invalid, *ignored]
    box.write("-bad", "mixed.jsonl", [*rows, row("good", usage(inp=2))])
    for n in range(3):
        box.write("-bad", f"binary-{n}.jsonl", []).write_bytes(b"\xff\xfe\x80\x81\n")

    result = box.scan("--json-only")

    scanned = result["scanned"]
    assert scanned["unparseable_lines"] == 7
    assert scanned["invalid_usage_rows"] == 9
    names = sorted(Path(u["file"]).name for u in scanned["unreadable_files"])
    assert names == ["binary-0.jsonl", "binary-1.jsonl", "binary-2.jsonl"]
    assert all(u["reason"] for u in scanned["unreadable_files"])
    assert scanned["turns"] == 21
    assert result["metrics"]["totals"]["input"] == 20_002
    [info] = [f for f in result["findings"] if f["severity"] == "INFO"]
    text = f"{info['title']} {info['fix']}"
    assert all(re.search(rf"\b{count}\b", text) for count in (7, 9, 3))


def test_unreadable_directory_is_reported_not_dropped(box: Sandbox) -> None:
    box.spread(20)
    locked = box.write("-locked", "s.jsonl", [row("x", usage(inp=1))]).parent
    locked.chmod(0)
    try:
        result = box.scan("--json-only")
    finally:
        locked.chmod(0o755)

    assert [u["file"] for u in result["scanned"]["unreadable_files"]] == [str(locked)]
    assert [f["severity"] for f in result["findings"]] == ["INFO"]


def test_symlinked_project_that_cannot_be_reached_is_reported(box: Sandbox) -> None:
    box.spread(20)
    vault = box.config / "vault"
    (vault / "project").mkdir(parents=True)
    link = box.config / "projects" / "-linked"
    link.symlink_to(vault / "project")
    vault.chmod(0)
    try:
        result = box.scan("--json-only")
    finally:
        vault.chmod(0o755)

    assert [u["file"] for u in result["scanned"]["unreadable_files"]] == [str(link)]
    assert [f["severity"] for f in result["findings"]] == ["INFO"]


def test_stray_file_among_projects_is_not_an_unreadable_directory(box: Sandbox) -> None:
    box.spread(20)
    (box.config / "projects" / ".DS_Store").write_bytes(b"x")

    assert box.scan("--json-only")["scanned"]["unreadable_files"] == []


@pytest.mark.parametrize("budget", ["0", "-1"])
def test_budget_prefix_must_be_a_positive_integer(box: Sandbox, budget: str) -> None:
    with pytest.raises(SystemExit) as raised:
        box.run("--budget-prefix", budget)

    assert raised.value.code == 2


@pytest.mark.parametrize(
    "content",
    [b"{broken\n", b'{"type": "assistant", "message": {}}\n', b"\xff\xfe\x80\n"],
    ids=["unparseable", "invalid-usage", "unreadable"],
)
def test_each_kind_of_skipped_input_alone_raises_the_info_finding(
    box: Sandbox, content: bytes
) -> None:
    box.spread(20)
    box.write("-bad", "bad.jsonl", []).write_bytes(content)

    findings = box.scan("--json-only")["findings"]

    assert [f["severity"] for f in findings] == ["INFO"]


@pytest.mark.parametrize("has_projects_dir", [True, False])
def test_no_projects_is_an_error_not_an_empty_report(
    box: Sandbox, has_projects_dir: bool
) -> None:
    if not has_projects_dir:
        (box.config / "projects").rmdir()

    _assert_error(box, *box.run())


@pytest.mark.parametrize(
    "turns",
    [[], ["{broken"], [row("old", usage(inp=5), age=timedelta(days=20))]],
    ids=["empty-file", "only-garbage", "only-old-turns"],
)
def test_window_without_a_usable_turn_is_an_error(box: Sandbox, turns: list) -> None:
    box.write("-p", "s.jsonl", turns)

    _assert_error(box, *box.run())


@pytest.mark.parametrize("relpath", ["sess-a.jsonl", "sess-a/subagents/x.jsonl"])
def test_scan_passes_when_the_running_session_is_found(
    box: Sandbox, monkeypatch, relpath: str
) -> None:
    box.write("-p", relpath, [row("m", usage(inp=5))])
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "sess-a")

    assert box.scan("--json-only")["scanned"]["turns"] == 1


@pytest.mark.parametrize("session_id", ["sess-a", "ess-a1", "-p", "sess-b"])
def test_missing_running_session_is_an_error(box: Sandbox, monkeypatch, session_id: str) -> None:
    box.write("-p", "sess-a1.jsonl", [row("m", usage(inp=5))])
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", session_id)

    _assert_error(box, *box.run())


def test_report_is_written_under_the_working_directory_and_named_on_stderr(
    box: Sandbox,
) -> None:
    box.write("-proj-alpha", "sess-big.jsonl", [row("a", usage(inp=80_000), OPUS)])
    box.write("-proj-beta", "sess-small.jsonl", [row("b", usage(inp=60_000), OPUS)])

    code, out, err = box.run()

    assert code == 0
    [report] = box.reports()
    as_of = re.search(r'"as_of":\s*"(\d{4}-\d{2}-\d{2})"', out).group(1)
    assert report.resolve() == (box.work / REPORT_DIR / f"audit-spend-{as_of}.md").resolve()
    assert report.name in err
    text = report.read_text()
    for wanted in ("-proj-alpha", "-proj-beta", "sess-big", "sess-small", OPUS):
        assert wanted in text
    assert text.index("MEDIUM") < text.index("LOW")
    assert "boot prefix median 70000 exceeds budget 50000" in text
    assert "single session holds 57.1% (>5%) of window spend" in text
    assert "top-tier models carry 100.0% (>60%) of turns - tiering gap" in text
    assert "Opus-weighted" in text and "not dollars" in text
    assert "unparseable" in text.lower()
    assert "Spend audit: clean." not in text


def test_same_day_rerun_overwrites_the_report(box: Sandbox) -> None:
    box.write("-p", "first-session.jsonl", [row("a", usage(inp=10))])
    box.scan()
    [report] = box.reports()
    report.write_text("stale content\n")
    box.write("-p", "second-session.jsonl", [row("b", usage(inp=20))])

    box.scan()

    assert box.reports() == [report]
    text = report.read_text()
    assert "second-session" in text
    assert "stale content" not in text


def test_json_only_writes_nothing(box: Sandbox) -> None:
    box.write("-p", "s.jsonl", [row("a", usage(inp=10))])

    result = box.scan("--json-only")

    assert result["audit"] == "spend"
    assert list(box.work.iterdir()) == []


def test_report_that_cannot_be_written_is_an_error(box: Sandbox) -> None:
    box.write("-p", "s.jsonl", [row("a", usage(inp=10))])
    (box.work / "docs").write_text("a file where the directory belongs")

    code, _, err = box.run()

    assert code == 1
    assert "audit-spend: " in err


@pytest.mark.parametrize("days", ["0", "-3", "1.5", "soon"])
def test_days_must_be_a_positive_integer(box: Sandbox, days: str) -> None:
    box.write("-p", "s.jsonl", [row("a", usage(inp=10))])

    with pytest.raises(SystemExit) as raised:
        box.run("--days", days)

    assert raised.value.code == 2
    assert box.reports() == []


@pytest.mark.parametrize("days", ["1000000", "9999999999"])
def test_days_beyond_the_calendar_is_an_error(box: Sandbox, days: str) -> None:
    box.write("-p", "s.jsonl", [row("a", usage(inp=10))])

    _assert_error(box, *box.run("--days", days))
