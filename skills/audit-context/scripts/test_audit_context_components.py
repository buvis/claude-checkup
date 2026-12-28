"""Tests for audit_context: rules, CLAUDE.md imports and SessionStart output are counted."""

import json
import os
import signal
from contextlib import contextmanager
from pathlib import Path

import audit_context
import pytest
from tokens import prose_tokens

HOOK_LABEL = "SessionStart hook output (newest session)"


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def _words(count: int) -> str:
    return "w " * count


def _attachment(content, event: str = "SessionStart", **extra) -> str:
    return json.dumps({
        "type": "attachment",
        "attachment": {"type": "hook_success", "hookEvent": event, "content": content, **extra},
    })


def _transcript(path: Path, *lines: str, mtime: int = 1_000) -> Path:
    _write(path, "\n".join(lines) + "\n")
    os.utime(path, (mtime, mtime))
    return path


@contextmanager
def _locked(path: Path):
    if not hasattr(os, "geteuid") or os.geteuid() == 0:
        pytest.skip("file modes do not stop this user from reading")
    path.chmod(0)
    try:
        yield path
    finally:
        path.chmod(0o700)


@contextmanager
def _deadline(seconds: int):
    """Fail instead of hanging; pytest.fail raises a BaseException, so no handler swallows it."""
    def expire(_signum, _frame):
        pytest.fail(f"still blocked after {seconds} s")

    previous = signal.signal(signal.SIGALRM, expire)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


def _run(config: Path) -> dict:
    return audit_context.run(config, mcp_tools=0, window=100_000)


def _found(report: dict) -> list:
    """Every counted component except the MCP estimate, so a double count is visible."""
    return sorted((c["label"], c["kind"], c["classification"], c["tokens"])
                  for c in report["components"] if c["kind"] != "mcp")


def _loaded(label: str, kind: str, words: int) -> tuple:
    return (label, kind, "always_loaded", prose_tokens(words))


def _hook_tokens(report: dict) -> list:
    return [c["tokens"] for c in report["components"] if c["kind"] == "hook-output"]


def test_default_limits():
    assert audit_context.MAX_TRANSCRIPT_BYTES == 200_000_000
    assert audit_context.MAX_DIR_ENTRIES == 10_000
    assert audit_context.MAX_TOTAL_INPUT_BYTES == 20_000_000


@pytest.mark.parametrize("with_transcript", [True, False])
def test_counts_every_always_loaded_component(tmp_path, with_transcript):
    _write(tmp_path / "rules" / "x.md", _words(20))
    _write(tmp_path / "CLAUDE.md", "@AGENTS.md\n")
    _write(tmp_path / "AGENTS.md", _words(40))
    _write(tmp_path / "projects" / "p" / "memory" / "MEMORY.md", _words(60))
    expected = [
        _loaded("rules/x.md", "rule", 20),
        _loaded("~/.claude/CLAUDE.md", "memory", 1),
        _loaded("import:AGENTS.md", "memory", 40),
        _loaded("p/memory/MEMORY.md", "memory", 60),
    ]
    if with_transcript:
        _transcript(tmp_path / "projects" / "p" / "s.jsonl", _attachment(_words(80)))
        expected.append(_loaded(HOOK_LABEL, "hook-output", 80))

    report = _run(tmp_path)

    assert _found(report) == sorted(expected)
    assert report["totals"]["always_loaded"] == sum(tokens for *_, tokens in expected)
    assert report["skipped"] == []


def test_counts_only_markdown_rules_and_lists_the_unreadable_one(tmp_path):
    rules = tmp_path / "rules"
    _write(rules / "style.md", _words(10))
    _write(rules / "style-2.md", _words(30))
    _write(rules / "style.md.bak", _words(50))
    _write(rules / "style.txt", _words(70))
    broken = rules / "broken.md"
    broken.mkdir()

    report = _run(tmp_path)

    assert _found(report) == [
        _loaded("rules/style-2.md", "rule", 30), _loaded("rules/style.md", "rule", 10)]
    assert report["skipped"] == [str(broken)]


def test_counts_only_whole_line_imports_outside_code_fences(tmp_path):
    names = ["first", "indented", "after", "inline", "bullet", "two", "fenced", "tilde", "nested"]
    for number, name in enumerate(names, start=1):
        _write(tmp_path / f"{name}.md", _words(number * 10))
    _write(tmp_path / "first.md", _words(9) + "\n@nested.md\n")
    text = "\n".join([
        "@first.md",
        "  @indented.md  ",
        "see @inline.md for more",
        "- @bullet.md",
        "@two.md words",
        "@",
        "```text",
        "@fenced.md",
        "```",
        "~~~",
        "@tilde.md",
        "~~~",
        "@absent.md",
        "@after.md",
    ])
    _write(tmp_path / "CLAUDE.md", text)

    report = _run(tmp_path)

    assert _found(report) == sorted([
        _loaded("~/.claude/CLAUDE.md", "memory", len(text.split())),
        _loaded("import:first.md", "memory", 10),
        _loaded("import:indented.md", "memory", 20),
        _loaded("import:after.md", "memory", 30),
    ])
    assert report["skipped"] == []  # a missing target is silent


@pytest.mark.parametrize("opener, inner", [
    ("```", "~~~"),
    ("~~~", "```"),
    ("````", "```"),
    ("`````text", "````"),
])
def test_fence_is_not_closed_by_another_or_a_shorter_marker(tmp_path, opener, inner):
    _write(tmp_path / "fenced.md", _words(50))
    _write(tmp_path / "after.md", _words(10))
    closer = opener.removesuffix("text")
    text = "\n".join([opener, inner, "@fenced.md", closer, "@after.md"])
    _write(tmp_path / "CLAUDE.md", text)

    report = _run(tmp_path)

    assert _found(report) == sorted([
        _loaded("~/.claude/CLAUDE.md", "memory", 5), _loaded("import:after.md", "memory", 10)])
    assert report["skipped"] == []


def test_resolves_imports_against_the_config_dir_and_home(tmp_path, monkeypatch):
    config, home, cwd = tmp_path / "config", tmp_path / "home", tmp_path / "cwd"
    _write(config / "docs" / "a.md", _words(10))
    _write(cwd / "docs" / "a.md", _words(500))
    _write(home / "shared.md", _words(30))
    absolute = _write(tmp_path / "elsewhere" / "abs.md", _words(50))
    _write(config / "CLAUDE.md", f"@docs/a.md\n@~/shared.md\n@{absolute}\n")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(cwd)

    report = _run(config)

    assert _found(report) == sorted([
        _loaded("~/.claude/CLAUDE.md", "memory", 3),
        _loaded("import:docs/a.md", "memory", 10),
        _loaded("import:~/shared.md", "memory", 30),
        _loaded(f"import:{absolute}", "memory", 50),
    ])


@pytest.mark.parametrize("target, named", [
    ("locked/notes.md", "locked"),
    ("locked/../notes.md", "locked"),
    ("nul\0byte.md", "nul"),
    ("~nosuchuser/x.md", "nosuchuser"),
])
def test_lists_an_import_that_cannot_be_resolved(tmp_path, target, named):
    _write(tmp_path / "locked" / "notes.md", _words(70))
    _write(tmp_path / "notes.md", _words(50))
    _write(tmp_path / "good.md", _words(10))
    _write(tmp_path / "CLAUDE.md", f"@{target}\n@good.md\n")

    with _locked(tmp_path / "locked"):
        report = _run(tmp_path)

    assert _found(report) == sorted([
        _loaded("~/.claude/CLAUDE.md", "memory", 2), _loaded("import:good.md", "memory", 10)])
    assert len(report["skipped"]) == 1
    assert named in report["skipped"][0]


def test_lists_an_import_that_cannot_be_read(tmp_path):
    _write(tmp_path / "CLAUDE.md", "@private.md\n@private-2.md\n")
    _write(tmp_path / "private-2.md", _words(10))
    private = _write(tmp_path / "private.md", _words(30))

    with _locked(private):
        report = _run(tmp_path)

    assert _found(report) == sorted([
        _loaded("~/.claude/CLAUDE.md", "memory", 2),
        _loaded("import:private-2.md", "memory", 10),
    ])
    assert report["skipped"] == [str(private)]


def test_counts_each_file_once(tmp_path):
    shared = _write(tmp_path / "shared" / "r.md", _words(10))
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "a.md").symlink_to(shared)
    (tmp_path / "rules" / "b.md").symlink_to(shared)
    _write(tmp_path / "projects" / "p" / "CLAUDE.md", _words(20))
    _write(tmp_path / "projects" / "p" / "memory" / "MEMORY.md", _words(30))
    _write(tmp_path / "AGENTS.md", _words(40))
    _write(tmp_path / "docs" / "AGENTS.md", _words(40))  # same name and text, another file
    imports = [
        "@CLAUDE.md", "@projects/p/CLAUDE.md", "@projects/p/memory/MEMORY.md", "@rules/a.md",
        "@shared/r.md", "@AGENTS.md", "@AGENTS.md", "@docs/../AGENTS.md", "@docs/AGENTS.md",
    ]
    _write(tmp_path / "CLAUDE.md", "\n".join(imports))

    report = _run(tmp_path)

    assert _found(report) == sorted([
        _loaded("rules/a.md", "rule", 10),
        _loaded("p/CLAUDE.md", "memory", 20),
        _loaded("p/memory/MEMORY.md", "memory", 30),
        _loaded("~/.claude/CLAUDE.md", "memory", len(imports)),
        _loaded("import:AGENTS.md", "memory", 40),
        _loaded("import:docs/AGENTS.md", "memory", 40),
    ])
    assert report["skipped"] == []


@pytest.mark.parametrize("data", [b"@AGENTS.md\n\xff\xfe\n", b"@AGENTS.md\n" + b"w " * 100])
def test_unreadable_global_memory_gives_no_component_and_no_imports(tmp_path, monkeypatch, data):
    monkeypatch.setattr(audit_context, "MAX_INPUT_BYTES", 100)
    _write(tmp_path / "AGENTS.md", _words(10))
    _write(tmp_path / "rules" / "x.md", _words(20))
    memory = _write(tmp_path / "CLAUDE.md", "@AGENTS.md\n")
    assert "import:AGENTS.md" in {label for label, *_ in _found(_run(tmp_path))}  # control

    memory.write_bytes(data)
    report = _run(tmp_path)

    assert _found(report) == [_loaded("rules/x.md", "rule", 20)]
    assert report["skipped"] == [str(memory)]


@pytest.mark.parametrize("relative", ["rules/bad.md", "bad.md"])
@pytest.mark.parametrize("make_bad", [
    lambda path: path.write_bytes(b"w " * 50 + b"w"),  # 101 bytes
    lambda path: path.write_bytes(b"words \xff\xfe"),
    pytest.param(getattr(os, "mkfifo", None), marks=pytest.mark.skipif(
        not hasattr(os, "mkfifo"), reason="os.mkfifo unavailable")),
], ids=["oversize", "invalid-utf8", "fifo"])
def test_rules_and_imports_must_be_small_utf8_regular_files(
        tmp_path, monkeypatch, relative, make_bad):
    monkeypatch.setattr(audit_context, "MAX_INPUT_BYTES", 100)
    _write(tmp_path / "rules" / "good.md", _words(50))  # 100 bytes, at the limit
    _write(tmp_path / "good.md", _words(50))
    _write(tmp_path / "CLAUDE.md", "@bad.md\n@good.md\n")
    make_bad(tmp_path / relative)

    with _deadline(10):
        report = _run(tmp_path)

    assert _found(report) == sorted([
        _loaded("~/.claude/CLAUDE.md", "memory", 2),
        _loaded("rules/good.md", "rule", 50),
        _loaded("import:good.md", "memory", 50),
    ])
    assert report["skipped"] == [str(tmp_path / relative)]


@pytest.mark.parametrize("names", [
    ["CLAUDE.md"],
    ["settings.json"],
    ["CLAUDE.md", "AGENTS.md"],
    ["CLAUDE.md", "rules/x.md"],
    ["settings.json", "rules/x.md"],
    ["settings.json", "CLAUDE.md", "AGENTS.md", "rules/x.md"],
], ids="+".join)
def test_input_budget_covers_every_kind_of_bounded_read(tmp_path, monkeypatch, names):
    texts = {"CLAUDE.md": "@AGENTS.md\n", "AGENTS.md": _words(40),
             "rules/x.md": _words(30), "settings.json": '{"model": "opus"}'}
    paths = [str(_write(tmp_path / name, texts[name])) for name in names]
    total = sum(os.path.getsize(path) for path in paths)
    prose = {path for path in paths if path.endswith(".md")}

    monkeypatch.setattr(audit_context, "MAX_TOTAL_INPUT_BYTES", total)
    at_limit = audit_context.run(tmp_path, mcp_tools=0)  # no window: settings.json is read
    assert len(_found(at_limit)) == len(prose)
    assert at_limit["skipped"] == []

    # One byte less: whatever the read order, only the file that is read last passes the budget.
    monkeypatch.setattr(audit_context, "MAX_TOTAL_INPUT_BYTES", total - 1)
    report = audit_context.run(tmp_path, mcp_tools=0)
    assert len(report["skipped"]) == 1
    assert report["skipped"][0] in paths
    assert len(_found(report)) == len(prose - set(report["skipped"]))


def test_input_budget_is_cumulative_and_starts_again_for_each_run(tmp_path, monkeypatch):
    first = _loaded("rules/a.md", "rule", 50)
    _write(tmp_path / "rules" / "a.md", _words(50))  # 100 bytes
    second = _write(tmp_path / "rules" / "b.md", _words(40))  # 80 bytes

    monkeypatch.setattr(audit_context, "MAX_TOTAL_INPUT_BYTES", 180)
    for _ in range(2):
        report = _run(tmp_path)
        assert _found(report) == [first, _loaded("rules/b.md", "rule", 40)]
        assert report["skipped"] == []

    monkeypatch.setattr(audit_context, "MAX_TOTAL_INPUT_BYTES", 179)
    report = _run(tmp_path)
    assert _found(report) == [first]
    assert report["skipped"] == [str(second)]


def test_directory_over_the_entry_limit_is_listed_and_truncated(tmp_path, monkeypatch):
    monkeypatch.setattr(audit_context, "MAX_DIR_ENTRIES", 3)
    rules = tmp_path / "rules"
    for name in ("c", "b", "a"):
        _write(rules / f"{name}.md", _words(10))
    at_limit = _run(tmp_path)
    assert [label for label, *_ in _found(at_limit)] == ["rules/a.md", "rules/b.md", "rules/c.md"]
    assert at_limit["skipped"] == []

    _write(rules / "d.md", _words(10))
    report = _run(tmp_path)

    assert len(_found(report)) == 3
    assert report["skipped"] == [str(rules)]


@pytest.mark.parametrize("directory, entry, counted", [
    ("projects", "{}/memory/m.md", 3),
    ("projects/p/memory", "{}.md", 3),
    ("projects/p", "{}.jsonl", 1),  # equal transcripts: one component, whichever are kept
])
def test_entry_limit_applies_to_every_project_directory(
        tmp_path, monkeypatch, directory, entry, counted):
    monkeypatch.setattr(audit_context, "MAX_DIR_ENTRIES", 3)
    limited = tmp_path / directory
    for name in ("c", "b", "a"):
        _write(limited / entry.format(name), _attachment(_words(10)))
    at_limit = _run(tmp_path)
    assert len(_found(at_limit)) == counted
    assert at_limit["skipped"] == []

    _write(limited / entry.format("d"), _attachment(_words(10)))
    report = _run(tmp_path)

    assert _found(report) != []
    assert len(_found(report)) == counted
    assert report["skipped"] == [str(limited)]


@pytest.mark.parametrize("relative, siblings", [
    ("rules", {"locked/memory/m.md", "p/memory/m.md"}),
    ("projects/locked", {"rules/x.md", "p/memory/m.md"}),
    ("projects/locked/memory", {"rules/x.md", "p/memory/m.md"}),
])
def test_unreadable_directory_is_listed_and_siblings_are_counted(tmp_path, relative, siblings):
    _write(tmp_path / "rules" / "x.md", _words(10))
    _write(tmp_path / "projects" / "locked" / "memory" / "m.md", _words(20))
    _write(tmp_path / "projects" / "p" / "memory" / "m.md", _words(30))

    with _locked(tmp_path / relative) as target:
        report = _run(tmp_path)

    assert {label for label, *_ in _found(report)} == siblings
    assert str(target) in report["skipped"]
    assert all(entry.startswith(str(target)) for entry in report["skipped"])


def test_sums_the_content_of_session_start_attachments_only(tmp_path):
    _transcript(
        tmp_path / "projects" / "p" / "s.jsonl",
        _attachment(_words(10), stdout=_words(500), command=_words(500)),
        json.dumps({"attachment": {
            "type": "hook_additional_context", "hookEvent": "SessionStart",
            "content": ["a b", "c", 7, None, {"text": "not counted"}]}}),
        _attachment({"text": "not counted"}),
        _attachment(None, stdout=_words(500)),
        _attachment(_words(500), event="SessionStartup"),
        _attachment(_words(500), event="UserPromptSubmit"),
        json.dumps({"hookEvent": "SessionStart", "content": _words(500)}),
        json.dumps({"attachment": "SessionStart"}),
        json.dumps(["attachment", "SessionStart"]),
        json.dumps("SessionStart"),
        "null",
        "{not json SessionStart",
        "",
        _attachment(_words(20)),
    )

    report = _run(tmp_path)

    assert _found(report) == [_loaded(HOOK_LABEL, "hook-output", 10 + 3 + 20)]
    assert report["skipped"] == []


@pytest.mark.parametrize("newest, words", [("a", 10), ("b", 30), ("c", 50)])
def test_reads_only_the_newest_transcript_directly_inside_a_project(tmp_path, newest, words):
    projects = tmp_path / "projects"
    for name, count in (("a", 10), ("b", 30), ("c", 50)):
        _transcript(projects / name / "s.jsonl", _attachment(_words(count)),
                    mtime=5_003 if name == newest else 5_002)  # one second apart
    for decoy in ("a/s/subagents.jsonl", "b/s.jsonl.bak", "b/s.json", "top.jsonl"):
        _transcript(projects / decoy, _attachment(_words(500)), mtime=9_000)

    assert _hook_tokens(_run(tmp_path)) == [prose_tokens(words)]


@pytest.mark.parametrize("lines", [
    [],
    [_attachment("")],
    [_attachment([])],
    [_attachment("some words", event="PreToolUse")],
])
def test_newest_transcript_without_session_start_output_adds_no_component(tmp_path, lines):
    project = tmp_path / "projects" / "p"
    _transcript(project / "old.jsonl", _attachment(_words(10)), mtime=1_000)
    assert _hook_tokens(_run(tmp_path)) == [prose_tokens(10)]  # control

    _transcript(project / "new.jsonl", *lines, mtime=2_000)
    report = _run(tmp_path)

    assert _found(report) == []
    assert report["skipped"] == []


def test_transcript_over_the_size_limit_is_listed_and_not_counted(tmp_path, monkeypatch):
    transcript = _transcript(tmp_path / "projects" / "p" / "s.jsonl", _attachment(_words(10)))
    size = transcript.stat().st_size

    monkeypatch.setattr(audit_context, "MAX_TRANSCRIPT_BYTES", size)
    at_limit = _run(tmp_path)
    assert _hook_tokens(at_limit) == [prose_tokens(10)]
    assert at_limit["skipped"] == []

    monkeypatch.setattr(audit_context, "MAX_TRANSCRIPT_BYTES", size - 1)
    report = _run(tmp_path)
    assert _hook_tokens(report) == []
    assert report["skipped"] == [str(transcript)]


@pytest.mark.parametrize("before, after", [
    (b"", b'{"text": "\xff\xfe"}\n'),
    (b'{"text": "\xff\xfe"}\n', b""),
])
def test_transcript_with_invalid_utf8_is_listed_and_not_counted(tmp_path, before, after):
    project = tmp_path / "projects" / "p"
    _transcript(project / "old.jsonl", _attachment(_words(30)), mtime=1_000)
    newest = _transcript(project / "new.jsonl", _attachment(_words(10)), mtime=2_000)
    control = _run(tmp_path)
    assert _hook_tokens(control) == [prose_tokens(10)]
    assert control["skipped"] == []

    newest.write_bytes(before + newest.read_bytes() + after)  # the mtime is now later still
    report = _run(tmp_path)

    assert _found(report) == []  # neither a part of this one nor the older transcript
    assert report["skipped"] == [str(newest)]


def test_newest_transcript_that_cannot_be_read_is_listed_and_not_replaced(tmp_path):
    project = tmp_path / "projects" / "p"
    _transcript(project / "old.jsonl", _attachment(_words(30)), mtime=1_000)
    newest = _transcript(project / "new.jsonl", _attachment(_words(10)), mtime=2_000)

    with _locked(newest):
        report = _run(tmp_path)

    assert _found(report) == []
    assert report["skipped"] == [str(newest)]


def test_deeply_nested_transcript_line_is_passed_over(tmp_path, monkeypatch):
    line = _attachment("DEEP")
    real_loads = json.loads

    def refuse_deep(text, *args, **kwargs):
        if "DEEP" in text:
            raise RecursionError
        return real_loads(text, *args, **kwargs)

    monkeypatch.setattr(json, "loads", refuse_deep)
    _transcript(tmp_path / "projects" / "p" / "s.jsonl",
                _attachment(_words(10)), line, _attachment(_words(20)))

    report = _run(tmp_path)

    assert _hook_tokens(report) == [prose_tokens(30)]
    assert report["skipped"] == []


def test_transcript_that_vanished_is_ignored(tmp_path):
    project = tmp_path / "projects" / "p"
    _transcript(project / "real.jsonl", _attachment(_words(10)))
    # A dangling link is listed by the directory and missing when it is examined.
    (project / "gone.jsonl").symlink_to(project / "removed")

    report = _run(tmp_path)

    assert _hook_tokens(report) == [prose_tokens(10)]
    assert report["skipped"] == []


def test_note_says_resumed_and_compacted_sessions_sum_every_attachment(tmp_path):
    note = _run(tmp_path)["note"]

    for term in ("resumed", "compacted", "SessionStart"):
        assert term in note
