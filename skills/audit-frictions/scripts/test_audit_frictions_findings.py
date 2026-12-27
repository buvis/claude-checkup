"""Tests for the threshold findings and the Markdown report of audit_frictions."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from test_frictions_fixtures import (
    CAT_BLOCK,
    COMMIT_BLOCK,
    HEAD_BLOCK,
    MODIFIED,
    NOT_READ,
    Sandbox,
    failed,
    hook,
    repeat,
    result,
)

HOOK_FIX = "add prompt-side prophylaxis (dispatch-prologue precedent)"
SHARED_FIX = "shared-writer contention, route writes through one owner (statectl precedent)"
READ_FIX = "read-first gap"


def _findings(box: Sandbox) -> list:
    out = box.scan("--json-only")
    assert all(f["audit"] == "frictions" for f in out["findings"])
    return [(f["severity"], f["title"], f["fix"]) for f in out["findings"]]


@pytest.mark.parametrize("count", [19, 20, 21])
def test_hook_blocked_head_fires_from_twenty(box: Sandbox, count: int) -> None:
    box.write("-p", "s.jsonl", repeat("h", count, "Bash", HEAD_BLOCK))

    title = f"hook-blocked `head` x{count} (>=20)"

    assert _findings(box) == ([("LOW", title, HOOK_FIX)] if count >= 20 else [])


def test_one_command_is_summed_over_scripts_and_projects(box: Sandbox) -> None:
    other = hook("python3 /x/other.py", "Blocked bash `cat`. No.")
    box.write("-a", "s.jsonl", repeat("a", 12, "Bash", CAT_BLOCK))
    box.write("-b", "s.jsonl", repeat("b", 11, "Bash", other))

    assert _findings(box) == [("LOW", "hook-blocked `cat` x23 (>=20)", HOOK_FIX)]


def test_different_commands_and_null_commands_make_no_finding(box: Sandbox) -> None:
    rows = (
        repeat("h", 19, "Bash", HEAD_BLOCK)
        + repeat("c", 19, "Bash", CAT_BLOCK)
        + repeat("v", 25, "Bash", COMMIT_BLOCK)
    )
    box.write("-p", "s.jsonl", rows)

    assert _findings(box) == []


def test_modified_since_read_on_state_json_is_summed_over_projects(box: Sandbox) -> None:
    box.write("-a", "s.jsonl", repeat("a", 10, "Edit", MODIFIED, "/w/state.json"))
    box.write("-b", "s.jsonl", repeat("b", 10, "Write", MODIFIED, "/w/state.json"))

    title = "file /w/state.json hit modified-since-read x20 (>=20)"

    assert _findings(box) == [("MEDIUM", title, SHARED_FIX)]


def test_modified_since_read_stays_quiet_below_twenty_per_file(box: Sandbox) -> None:
    rows = repeat("a", 19, "Edit", MODIFIED, "/w/state.json") + repeat(
        "b", 19, "Edit", MODIFIED, "/w/x/state.json"
    )
    box.write("-p", "s.jsonl", rows)

    assert _findings(box) == []


def test_edit_before_read_fires_only_for_the_project_that_reaches_twenty(box: Sandbox) -> None:
    box.write("-proj-busy", "s.jsonl", repeat("a", 20, "Edit", NOT_READ, "/w/a.py"))
    box.write("-proj-busy-2", "s.jsonl", repeat("b", 19, "Edit", NOT_READ, "/w/a.py"))

    title = "Edit-before-Read x20 (>=20) in -proj-busy"

    assert _findings(box) == [("LOW", title, READ_FIX)]


def test_bash_errors_that_quote_the_phrases_make_no_finding(box: Sandbox) -> None:
    box.write("-p", "s.jsonl", repeat("b", 25, "Bash", f"log: {NOT_READ} {MODIFIED}"))

    assert _findings(box) == []


def _noisy(box: Sandbox) -> None:
    rows = repeat("h", 20, "Bash", HEAD_BLOCK) + repeat(
        "m", 20, "Edit", MODIFIED, "/w/state.json"
    )
    box.write("-proj-alpha", "s.jsonl", rows)
    box.write("-proj-beta", "s.jsonl", [result("z", "boom")])


def test_findings_are_ranked_and_summed_by_severity(box: Sandbox) -> None:
    _noisy(box)

    out = box.scan("--json-only")

    assert [f["severity"] for f in out["findings"]] == ["MEDIUM", "LOW"]
    assert out["summary"] == {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 1, "LOW": 1, "INFO": 0}


def test_report_is_written_dated_below_the_working_directory(box: Sandbox) -> None:
    _noisy(box)
    before = datetime.now(timezone.utc).date()

    code, out, err = box.run()

    after = datetime.now(timezone.utc).date()
    (path,) = box.reports()
    assert code == 0
    assert '"audit"' in out
    folder = box.work / "docs" / "dev" / "project-management" / "audit-results"
    assert path.parent.resolve() == folder.resolve()
    local = datetime.now().date()
    assert path.name in {f"audit-frictions-{d.isoformat()}.md" for d in (before, after, local)}
    assert path.name in err


def test_json_only_writes_no_report(box: Sandbox) -> None:
    _noisy(box)

    box.scan("--json-only")

    assert box.reports() == []


def test_report_holds_note_findings_projects_and_privacy_warning(box: Sandbox) -> None:
    _noisy(box)
    note = box.scan("--json-only")["scanned"]["string_presence_is_not_evidence"]

    text = box.report()

    medium = text.index("file /w/state.json hit modified-since-read x20 (>=20)")
    low = text.index("hook-blocked `head` x20 (>=20)")
    assert text.index(note) < medium < low
    assert "-proj-alpha" in text and "-proj-beta" in text
    lowered = text.lower()
    assert all(word in lowered for word in ("private", "commit", "share"))
    assert "Frictions audit: clean." not in text


def test_report_of_a_scan_without_errors_is_clean(box: Sandbox) -> None:
    box.write("-p", "s.jsonl", [result("a", HEAD_BLOCK, is_error=False)])

    text = box.report()

    assert "Frictions audit: clean." in text
    assert "prefer_tools.py" not in text


def test_report_shows_the_twenty_most_frequent_messages_whole(box: Sandbox) -> None:
    tail = "y" * 500
    messages = [f"failure-{i:02d}\nline two {tail} end-{i:02d}" for i in range(27)]
    rows = []
    for i, message in enumerate(messages):
        rows += repeat(f"m{i}", 40 - i, "Bash", message)
    box.write("-p", "s.jsonl", rows)

    text = box.report()

    assert all(message in text for message in messages[:20])
    assert not any(f"failure-{i:02d}" in text for i in range(20, 27))
    assert any(
        "distinct" in line and "more" in line and re.search(r"\b7\b", line)
        for line in text.splitlines()
    )


@pytest.mark.parametrize("ticks", [3, 4])
def test_report_fence_is_longer_than_backticks_in_the_message(box: Sandbox, ticks: int) -> None:
    message = f"before\n{'`' * ticks}\n# not a heading\nafter"
    box.write("-p", "s.jsonl", failed("a", "Bash", message))

    text = box.report()

    opening = "(`{%d,})[^`\n]*\n" % (ticks + 1)
    assert re.search(opening + re.escape(message) + r"\n\1(?!`)", text)


def test_report_table_cells_escape_pipes_and_newlines(box: Sandbox) -> None:
    rows = failed("a", "Edit", MODIFIED, "/w/a|b.py") + failed(
        "b", "Edit", MODIFIED, "/w/two\nlines.py"
    )
    box.write("-p", "s.jsonl", rows)

    text = box.report()

    table = [line for line in text.splitlines() if line.startswith("|")]
    assert any("/w/a\\|b.py" in line for line in table)
    assert not any("a|b.py" in line for line in table)
    assert any("/w/two" in line and "lines.py" in line for line in table)


def test_report_is_written_in_whichever_directory_the_run_starts(
    box: Sandbox, tmp_path: Path, monkeypatch
) -> None:
    _noisy(box)
    other = tmp_path / "second"
    other.mkdir()
    monkeypatch.chdir(other)

    code, _, err = box.run("--project", "alpha")

    assert code == 0, err
    assert box.reports() == []
    (path,) = other.rglob("audit-frictions-*.md")
    assert "-proj-beta" not in path.read_text(encoding="utf-8")
