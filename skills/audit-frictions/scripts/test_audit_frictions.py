"""Tests for the transcript mining and metrics of audit_frictions."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from test_frictions_fixtures import (
    CACHE,
    CAT_BLOCK,
    COMMIT_BLOCK,
    HEAD_BLOCK,
    MODIFIED,
    NOT_READ,
    WARDEN_BLOCK,
    Sandbox,
    failed,
    hook,
    repeat,
    result,
    use,
)

NO_CLASSES = {"has not been read yet": 0, "modified since read": 0}


def _three_classes(box: Sandbox) -> dict:
    box.write(
        "-proj-alpha",
        "s1.jsonl",
        repeat("nr", 3, "Edit", NOT_READ, "/w/a.py")
        + repeat("ms", 2, "Write", MODIFIED, "/w/state.json"),
    )
    box.write(
        "-proj-beta",
        "s2/subagents/deep/agent-1.jsonl",
        failed("hb", "Bash", HEAD_BLOCK) + failed("nr-b", "MultiEdit", NOT_READ, "/w/b.py"),
    )
    return box.scan("--json-only")


def test_output_reports_audit_name_and_scan_counts(box: Sandbox) -> None:
    before = datetime.now(timezone.utc).date().isoformat()
    out = _three_classes(box)
    after = datetime.now(timezone.utc).date().isoformat()

    assert out["audit"] == "frictions"
    assert set(out) == {"audit", "scanned", "findings", "summary", "metrics"}
    scanned = out["scanned"]
    note = scanned.pop("string_presence_is_not_evidence")
    assert all(w in note for w in ("is_error", "2026-07-14", "subagent_prompt_overrun"))
    assert Path(scanned.pop("config_dir")).resolve() == box.config.resolve()
    assert scanned.pop("as_of") in (before, after)
    assert scanned == {
        "days": 30,
        "project": None,
        "projects": 2,
        "files": 2,
        "error_events": 7,
        "unparseable_lines": 0,
        "unreadable_files": [],
    }
    assert out["findings"] == []
    assert out["summary"] == dict.fromkeys(("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"), 0)


def test_three_error_classes_give_exact_counts_and_whole_messages(box: Sandbox) -> None:
    metrics = _three_classes(box)["metrics"]

    assert metrics["errors_by_tool"] == {"Edit": 3, "Write": 2, "Bash": 1, "MultiEdit": 1}
    assert metrics["error_classes"] == {"has not been read yet": 4, "modified since read": 2}
    assert metrics["messages"] == [
        {
            "message": NOT_READ,
            "count": 4,
            "tools": {"Edit": 3, "MultiEdit": 1},
            "projects": {"-proj-alpha": 3, "-proj-beta": 1},
        },
        {
            "message": MODIFIED,
            "count": 2,
            "tools": {"Write": 2},
            "projects": {"-proj-alpha": 2},
        },
        {
            "message": HEAD_BLOCK,
            "count": 1,
            "tools": {"Bash": 1},
            "projects": {"-proj-beta": 1},
        },
    ]
    assert metrics["modified_since_read_files"] == [{"file": "/w/state.json", "count": 2}]


def test_each_project_gets_its_own_metrics(box: Sandbox) -> None:
    projects = _three_classes(box)["metrics"]["projects"]

    assert set(projects) == {"-proj-alpha", "-proj-beta"}
    alpha, beta = projects["-proj-alpha"], projects["-proj-beta"]
    keys = {
        "errors_by_tool",
        "error_classes",
        "modified_since_read_files",
        "edits_by_file",
        "blocked_hooks",
        "raw_blocks",
    }
    assert set(alpha) == set(beta) == keys
    assert alpha["errors_by_tool"] == {"Edit": 3, "Write": 2}
    assert beta["errors_by_tool"] == {"Bash": 1, "MultiEdit": 1}
    assert alpha["error_classes"] == {"has not been read yet": 3, "modified since read": 2}
    assert beta["error_classes"] == {"has not been read yet": 1, "modified since read": 0}
    assert alpha["blocked_hooks"] == []
    assert [b["command"] for b in beta["blocked_hooks"]] == ["head"]
    assert beta["modified_since_read_files"] == []
    assert beta["edits_by_file"] == [{"file": "/w/b.py", "count": 1}]


def test_long_and_numerous_messages_are_kept_byte_identical(box: Sandbox) -> None:
    long_message = ("x\u00e9 |`\t\n" * 80)[:499] + " "
    others = [f"failure {n:02d}" for n in range(60)]
    rows = repeat("long", 2, "Bash", long_message)
    for n, text in enumerate(others):
        rows += failed(f"o{n}", "Bash", text)
    box.write("-p", "s.jsonl", rows)

    messages = box.metrics()["messages"]

    assert len(long_message) == 500
    assert [m["message"] for m in messages] == [long_message, *others]
    assert [m["count"] for m in messages[:2]] == [2, 1]


def test_error_string_outside_an_error_tool_result_counts_zero(box: Sandbox) -> None:
    quoting = f"task_aborts: subagent_prompt_overrun {HEAD_BLOCK} {NOT_READ}"
    assistant = result("e", quoting)
    assistant["type"] = "assistant"
    no_flag = result("d", quoting)
    del no_flag["message"]["content"][0]["is_error"]
    plain = {"type": "user", "message": {"role": "user", "content": quoting}}
    text = {
        "type": "user",
        "message": {"content": [{"type": "text", "text": quoting, "is_error": True}]},
        "toolUseResult": {"is_error": True, "content": quoting},
    }
    rows = [
        use("a", "Edit", "/w/a.py"),
        result("a", quoting, is_error=False),
        result("b", quoting, is_error="true"),
        result("c", quoting, is_error=1),
        no_flag,
        assistant,
        plain,
        text,
    ]
    box.write("-p", "s.jsonl", rows)

    out = box.scan("--json-only")

    assert out["scanned"]["error_events"] == 0
    assert out["findings"] == []
    metrics = out["metrics"]
    assert metrics["errors_by_tool"] == {}
    assert metrics["messages"] == []
    assert metrics["error_classes"] == NO_CLASSES
    assert metrics["blocked_hooks"] == metrics["raw_blocks"] == []
    assert metrics["modified_since_read_files"] == []


def test_unknown_or_missing_tool_use_id_counts_under_question_mark(box: Sandbox) -> None:
    box.write("-p", "other.jsonl", [use("elsewhere", "Edit", "/w/a.py")])
    rows = [
        result("elsewhere", NOT_READ),
        result("nowhere", MODIFIED),
        result(None, "boom"),
        result(None, "boom"),
    ] + failed("k", "Read", "boom")
    box.write("-p", "s.jsonl", rows)

    out = box.scan("--json-only")

    assert out["scanned"]["error_events"] == 5
    assert out["metrics"]["errors_by_tool"] == {"?": 4, "Read": 1}
    assert out["metrics"]["error_classes"] == {
        "has not been read yet": 1,
        "modified since read": 1,
    }
    assert out["metrics"]["messages"][0]["tools"] == {"?": 2, "Read": 1}


def test_classes_ignore_other_tools_and_hook_blocks(box: Sandbox) -> None:
    block = hook("python3 /x/guard.py", "file has not been read yet, modified since read", "Edit")
    rows = (
        failed("b", "Bash", f"grep output: {NOT_READ} {MODIFIED}")
        + failed("r", "Read", MODIFIED, "/w/r.py")
        + failed("h", "Edit", block, "/w/h.py")
        + failed("n", "NotebookEdit", MODIFIED, "/w/n.ipynb")
    )
    box.write("-p", "s.jsonl", rows)

    metrics = box.metrics()

    assert metrics["error_classes"] == {"has not been read yet": 0, "modified since read": 1}
    assert metrics["modified_since_read_files"] == [{"file": "/w/n.ipynb", "count": 1}]


def test_content_blocks_are_joined_and_odd_content_still_counts(box: Sandbox) -> None:
    blocks = [
        {"type": "text", "text": "first"},
        {"type": "image", "source": {}},
        {"type": "text", "text": "second"},
    ]
    rows = (
        failed("a", "Bash", blocks)
        + failed("b", "Bash", None)
        + failed("c", "Bash", 42)
        + failed("d", "Bash", [{"type": "image"}])
        + failed("e", "Bash", "")
    )
    box.write("-p", "s.jsonl", rows)

    messages = box.metrics()["messages"]

    assert [(m["message"], m["count"]) for m in messages] == [("", 4), ("first\nsecond", 1)]


def test_hook_blocks_are_attributed_to_plugin_script_and_command(box: Sandbox) -> None:
    local = hook("bash /x/my-plugins/cache/guard.sh", "Blocked bash `tail`. No.", "Edit")
    rows = (
        repeat("h", 3, "Bash", HEAD_BLOCK)
        + repeat("c", 2, "Bash", CAT_BLOCK)
        + failed("v", "Bash", COMMIT_BLOCK)
        + repeat("l", 4, "Edit", local)
    )
    box.write("-p", "s.jsonl", rows)

    metrics = box.metrics()

    blocked = metrics["blocked_hooks"]
    assert blocked == [
        {"plugin": None, "script": "guard.sh", "command": "tail", "count": 4},
        {"plugin": "aegis", "script": "prefer_tools.py", "command": "head", "count": 3},
        {"plugin": "aegis", "script": "dispatch.py", "command": "cat", "count": 2},
        {"plugin": "aegis", "script": "validate_commit_msg.py", "command": None, "count": 1},
    ]
    assert metrics["raw_blocks"] == []


def test_plugin_name_comes_from_the_cache_path(box: Sandbox) -> None:
    other = hook(f"python3 {CACHE}/warden/1.2.0/scripts/gate.py", "no")
    box.write("-p", "s.jsonl", failed("w", "Bash", other))

    assert box.metrics()["blocked_hooks"] == [
        {"plugin": "warden", "script": "gate.py", "command": None, "count": 1}
    ]


def test_unparseable_hook_blocks_go_to_raw_and_quotes_do_not(box: Sandbox) -> None:
    no_script = "PreToolUse:Edit hook error: [warden]: denied"
    rows = (
        repeat("w", 2, "Bash", WARDEN_BLOCK)
        + failed("n", "Edit", no_script)
        + failed("q", "Bash", "log: " + HEAD_BLOCK)
        + failed("p", "Bash", HEAD_BLOCK.replace("PreToolUse", "PostToolUse"))
    )
    box.write("-p", "s.jsonl", rows)

    metrics = box.metrics()

    assert metrics["raw_blocks"] == [
        {"message": WARDEN_BLOCK, "count": 2},
        {"message": no_script, "count": 1},
    ]
    assert metrics["blocked_hooks"] == []


def test_edits_are_ranked_by_file_and_cut_to_the_top_ten(box: Sandbox) -> None:
    tools = ("Edit", "Write", "MultiEdit", "NotebookEdit")
    rows = [use("read", "Read", "/w/read-only.py")]
    for f in range(12):
        for n in range(f + 1):
            rows.append(use(f"e{f}-{n}", tools[n % 4], f"/w/f{f:02d}"))
    box.write("-p", "s.jsonl", rows + failed("x", "Bash", "boom"))

    metrics = box.metrics()

    expected = [{"file": f"/w/f{f:02d}", "count": f + 1} for f in range(11, 1, -1)]
    assert metrics["edits_by_file"] == expected
    assert metrics["projects"]["-p"]["edits_by_file"] == expected


def test_modified_since_read_lists_every_file_ranked(box: Sandbox) -> None:
    rows = []
    for f in range(12):
        rows += repeat(f"m{f}", f + 1, "Edit", MODIFIED, f"/w/f{f:02d}")
    box.write("-p", "s.jsonl", rows)

    files = box.metrics()["modified_since_read_files"]

    assert files == [{"file": f"/w/f{f:02d}", "count": f + 1} for f in range(11, -1, -1)]


def test_rows_copied_into_a_resumed_session_count_once(box: Sandbox) -> None:
    shared = failed("shared", "Edit", NOT_READ, "/w/a.py")
    box.write("-p", "a.jsonl", shared)
    box.write("-p", "b.jsonl", shared + failed("own", "Edit", NOT_READ, "/w/a.py"))
    box.write("-q", "c.jsonl", shared)

    out = box.scan("--json-only")

    assert out["scanned"]["error_events"] == 2
    assert out["metrics"]["errors_by_tool"] == {"Edit": 2}
    assert out["metrics"]["edits_by_file"] == [{"file": "/w/a.py", "count": 2}]


@pytest.mark.parametrize(
    ("args", "expected"), [((), 3), (("--days", "40"), 4), (("--days", "1"), 2)]
)
def test_window_uses_row_timestamps(box: Sandbox, args: tuple, expected: int) -> None:
    undated = result("u", "boom")
    del undated["timestamp"]
    garbled = result("g", "boom")
    garbled["timestamp"] = "not a time"
    rows = [
        undated,
        garbled,
        result("w", "boom", age=timedelta(days=29)),
        result("o", "boom", age=timedelta(days=31)),
        use("old-edit", "Edit", "/w/a.py", age=timedelta(days=45)),
    ]
    box.write("-p", "s.jsonl", rows)

    out = box.scan("--json-only", *args)

    assert out["scanned"]["error_events"] == expected
    assert out["metrics"]["edits_by_file"] == []


def test_tool_use_older_than_the_window_still_names_the_tool_and_file(box: Sandbox) -> None:
    old = use("a", "Edit", "/w/old.py", age=timedelta(days=45))
    box.write("-p", "s.jsonl", [old, result("a", MODIFIED)])

    metrics = box.metrics()

    assert metrics["errors_by_tool"] == {"Edit": 1}
    assert metrics["modified_since_read_files"] == [{"file": "/w/old.py", "count": 1}]
    assert metrics["edits_by_file"] == []


def test_files_last_modified_before_the_window_are_not_read(box: Sandbox) -> None:
    box.write("-old", "s.jsonl", [result("a", "boom")], age_days=40)
    box.write("-new", "s.jsonl", [result("b", "boom")])

    scanned = box.scan("--json-only")["scanned"]

    assert (scanned["files"], scanned["projects"], scanned["error_events"]) == (1, 1, 1)
    assert box.scan("--json-only", "--days", "60")["scanned"]["files"] == 2


@pytest.mark.parametrize("text", ["github.com/buvis/foo", "github-com-buvis-foo"])
def test_project_filter_matches_directory_names(box: Sandbox, text: str) -> None:
    box.write("-src-github-com-buvis-foo", "s.jsonl", [result("a", "one")])
    box.write("-src-github-com-buvis-foo-docs", "s.jsonl", [result("b", "two")])
    box.write("-src-github_com-buvis-foo", "s.jsonl", [result("c", "three")])
    box.write("-src-github-com-buvis-bar", "s.jsonl", [result("d", "four")])

    out = box.scan("--json-only", "--project", text)

    assert set(out["metrics"]["projects"]) == {
        "-src-github-com-buvis-foo",
        "-src-github-com-buvis-foo-docs",
    }
    assert out["scanned"]["error_events"] == 2


def test_project_filter_is_reported_and_no_match_fails(box: Sandbox) -> None:
    box.write("-proj-beta", "s.jsonl", [result("a", "boom")])

    assert box.scan("--json-only", "--project", "beta")["scanned"]["project"] == "beta"
    code, out, err = box.run("--json-only", "--project", "gamma")

    assert code == 1
    assert out == ""
    assert err.strip()


@pytest.mark.parametrize("stale", [False, True])
def test_no_scanned_transcript_fails_with_empty_stdout(box: Sandbox, stale: bool) -> None:
    if stale:
        box.write("-p", "s.jsonl", [result("a", "boom")], age_days=40)

    code, out, err = box.run()

    assert code == 1
    assert out == ""
    assert err.strip()
    assert box.reports() == []


@pytest.mark.parametrize("days", ["0", "-1", "soon"])
def test_days_must_be_a_positive_integer(box: Sandbox, days: str) -> None:
    box.write("-p", "s.jsonl", [result("a", "boom")])

    code, out, err = box.run("--json-only", "--days", days)

    assert code not in (0, None)
    assert out == ""
    assert err.strip()


def test_bad_lines_are_counted_and_reported_as_incomplete(box: Sandbox) -> None:
    rows = ["{not json", "[1, 2]", "42", result("a", "boom")]
    box.write("-p", "s.jsonl", rows)

    out = box.scan("--json-only")

    assert out["scanned"]["unparseable_lines"] == 3
    assert out["scanned"]["error_events"] == 1
    (finding,) = out["findings"]
    assert (finding["severity"], finding["audit"]) == ("INFO", "frictions")
    assert finding["title"].startswith("incomplete scan: ")
    assert "3" in finding["title"]
    assert out["summary"]["INFO"] == 1


def test_odd_inner_shapes_are_skipped_without_crashing(box: Sandbox) -> None:
    bad_input = use("bad", "Edit")
    bad_input["message"]["content"][0]["input"] = "/w/a.py"
    rows = [
        {"type": "user", "message": "text"},
        {"type": "user", "message": {"content": ["loose", 3, None]}},
        {"type": "assistant", "message": {"content": "text"}},
        {"type": "user"},
        bad_input,
        result("bad", NOT_READ),
    ]
    box.write("-p", "s.jsonl", rows)

    out = box.scan("--json-only")

    assert out["scanned"]["error_events"] == 1
    assert out["metrics"]["errors_by_tool"] == {"Edit": 1}
    assert out["metrics"]["edits_by_file"] == []


@pytest.mark.skipif(
    not hasattr(os, "geteuid") or os.geteuid() == 0, reason="needs file permissions"
)
def test_unreadable_file_and_directory_are_listed_and_scan_continues(box: Sandbox) -> None:
    box.write("-p", "good.jsonl", [result("a", "boom")])
    locked = box.write("-p", "locked.jsonl", [result("b", "boom")])
    hidden = box.write("-p", "sealed/in.jsonl", [result("c", "boom")]).parent
    locked.chmod(0)
    hidden.chmod(0)
    try:
        out = box.scan("--json-only")
    finally:
        locked.chmod(0o600)
        hidden.chmod(0o700)

    unreadable = out["scanned"]["unreadable_files"]
    assert sorted(Path(u["file"]).name for u in unreadable) == ["locked.jsonl", "sealed"]
    assert all(u["reason"] for u in unreadable)
    assert out["scanned"]["error_events"] == 1
    assert [f["severity"] for f in out["findings"]] == ["INFO"]
    assert out["findings"][0]["title"].startswith("incomplete scan: ")


def test_symlinked_project_directory_is_scanned(box: Sandbox, tmp_path: Path) -> None:
    target = tmp_path / "elsewhere"
    target.mkdir()
    (target / "s.jsonl").write_text(json.dumps(result("a", "boom")) + "\n", encoding="utf-8")
    (box.config / "projects" / "-linked").symlink_to(target, target_is_directory=True)

    assert set(box.metrics()["projects"]) == {"-linked"}


LONE_HIGH = "\ud83d"
LONE_LOW = "\udc00"
# Its UTF-16 high surrogate is D83C, so an intact pair never looks like LONE_HIGH.
PARTY = "\U0001f389"
NEEDS_PERMISSIONS = pytest.mark.skipif(
    not hasattr(os, "geteuid") or os.geteuid() == 0, reason="needs file permissions"
)


def _strings(value: object) -> list:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        value = [*value.keys(), *value.values()]
    if isinstance(value, list):
        return [s for item in value for s in _strings(item)]
    return []


def _surrogate_rows() -> list:
    cut = f"build log {LONE_HIGH} was cut"
    block = f"PreToolUse:Bash hook error: [warden] denied {LONE_LOW} here"
    return (
        repeat("cut", 2, "Bash", cut)
        + failed("blk", "Bash", block)
        + failed("ok", "Bash", f"party {PARTY} over")
    )


def test_lone_surrogates_are_removed_from_json_and_events_still_count(box: Sandbox) -> None:
    box.write("-p", "s.jsonl", _surrogate_rows())

    code, raw, err = box.run("--json-only")

    assert code == 0, err
    assert "\\ud83d" not in raw.lower()
    assert "\\udc00" not in raw.lower()
    out = json.loads(raw)
    for text in _strings(out):
        text.encode("utf-8")
    assert out["scanned"]["error_events"] == 4
    cut, *others = out["metrics"]["messages"]
    assert cut["count"] == 2
    assert cut["message"].startswith("build log ")
    assert cut["message"].endswith(" was cut")
    assert f"party {PARTY} over" in [m["message"] for m in others]
    (blocked,) = out["metrics"]["raw_blocks"]
    assert blocked["message"].startswith("PreToolUse:Bash hook error: [warden] denied ")
    assert blocked["message"].endswith(" here")


def test_lone_surrogates_in_names_paths_and_text_blocks_keep_attribution(box: Sandbox) -> None:
    blocks = [{"type": "text", "text": f"list {LONE_LOW} message"}]
    box.write(
        "-p",
        "s.jsonl",
        failed("tool", f"mcp__{LONE_HIGH}", "named")
        + failed("path", "Edit", MODIFIED, f"/w/{LONE_LOW}.py")
        + failed("list", "Bash", blocks),
    )

    code, raw, err = box.run("--json-only")

    assert code == 0, err
    out = json.loads(raw)
    for text in _strings(out):
        text.encode("utf-8")
    metrics = out["metrics"]
    assert metrics["errors_by_tool"] == {"mcp__?": 1, "Edit": 1, "Bash": 1}
    assert metrics["edits_by_file"] == [{"file": "/w/?.py", "count": 1}]
    assert metrics["modified_since_read_files"] == [{"file": "/w/?.py", "count": 1}]
    assert "list ? message" in [m["message"] for m in metrics["messages"]]


def test_lone_surrogates_do_not_break_the_markdown_report_run(box: Sandbox) -> None:
    box.write("-p", "s.jsonl", _surrogate_rows())

    code, raw, err = box.run()

    assert code == 0, err
    raw.encode("utf-8")
    assert "\\ud83d" not in raw.lower()
    (path,) = box.reports()
    assert path.read_text(encoding="utf-8").strip()


@NEEDS_PERMISSIONS
@pytest.mark.parametrize("args", [(), ("--json-only",)])
def test_scan_that_could_open_no_transcript_fails(box: Sandbox, args: tuple) -> None:
    locked = [
        box.write("-p", "one.jsonl", [result("a", "boom")]),
        box.write("-q", "sub/two.jsonl", [result("b", "boom")]),
    ]
    for path in locked:
        path.chmod(0)
    try:
        code, out, err = box.run(*args)
    finally:
        for path in locked:
            path.chmod(0o600)

    assert code == 1
    assert out == ""
    assert "2 unreadable" in err
    assert "Permission denied" in err
    assert box.reports() == []


@NEEDS_PERMISSIONS
def test_readable_transcript_outside_the_project_filter_is_no_scan(box: Sandbox) -> None:
    box.write("-other", "good.jsonl", [result("a", "boom")])
    locked = box.write("-wanted", "locked.jsonl", [result("b", "boom")])
    locked.chmod(0)
    try:
        code, out, err = box.run("--json-only", "--project", "wanted")
    finally:
        locked.chmod(0o600)

    assert code == 1
    assert out == ""
    assert err.strip()


@NEEDS_PERMISSIONS
@pytest.mark.parametrize("readable", [[0], [1], [1, 2]])
def test_scanned_files_counts_only_opened_transcripts(box: Sandbox, readable: list) -> None:
    for n, events in enumerate(readable):
        rows = [result(f"r{n}-{i}", "boom") for i in range(events)]
        box.write("-p", f"good{n}.jsonl", rows)
    locked = box.write("-p", "locked.jsonl", [result("x", "boom")])
    locked.chmod(0)
    try:
        scanned = box.scan("--json-only")["scanned"]
    finally:
        locked.chmod(0o600)

    assert scanned["files"] == len(readable)
    assert scanned["error_events"] == sum(readable)
    assert [Path(u["file"]).name for u in scanned["unreadable_files"]] == ["locked.jsonl"]
