"""Tests for audit_context.run(): classification, totals, settings exclusion."""

import builtins
import errno
import io
import json
import os
import signal
import sys
import tracemalloc
import uuid
from pathlib import Path

import audit_context
import pytest


def _skill(skills_dir: Path, name: str, desc_words: int, body_words: int) -> None:
    fm = f"---\nname: {name}\ndescription: {' '.join(['w'] * desc_words)}\n---\n"
    body = " ".join(["b"] * body_words)
    path = skills_dir / name / "SKILL.md"
    path.parent.mkdir(parents=True)
    path.write_text(fm + body)


def test_run_classifies_totals_and_excludes_settings(tmp_path):
    (tmp_path / "CLAUDE.md").write_text("alpha beta gamma")
    (tmp_path / "settings.json").write_text(
        '{"x": "' + "y" * 5000 + '"}'
    )  # must be ignored
    _skill(tmp_path / "skills", "foo", desc_words=4, body_words=100)

    res = audit_context.run(tmp_path, mcp_tools=10, window=100_000)

    labels = [c["label"] for c in res["components"]]
    assert not any("settings.json" in label for label in labels)  # not context overhead

    mcp = next(c for c in res["components"] if c["kind"] == "mcp")
    assert mcp["tokens"] == 500 and mcp["classification"] == "always_loaded"

    body = next(c for c in res["components"] if c["label"] == "skill:foo (body)")
    assert body["classification"] == "on_demand"

    snippet = next(c for c in res["components"] if c["label"] == "skill:foo")
    assert snippet["classification"] == "always_loaded"

    assert res["totals"]["always_loaded"] >= 500
    assert res["pct_of_window"] == round(
        100 * res["totals"]["loaded_overhead"] / 100_000, 1
    )


def test_plugin_agent_description_is_hidden_tax(tmp_path):
    cache = tmp_path / "plugins" / "cache" / "official" / "p" / "1.0.0"
    (cache / "agents").mkdir(parents=True)
    (cache / "agents" / "a.md").write_text(
        "---\nname: a\ndescription: d d d\n---\nbody body"
    )
    (tmp_path / "plugins" / "installed_plugins.json").write_text(
        json.dumps({"plugins": {"p@official": [{"version": "1.0.0"}]}})
    )

    res = audit_context.run(tmp_path, mcp_tools=0, window=200_000)
    agent = next(c for c in res["components"] if c["label"] == "p:a")
    assert agent["classification"] == "hidden_tax"


def test_run_lists_project_memory_once(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(audit_context, "_project_memory", lambda *args: calls.append(args) or [])
    audit_context.run(tmp_path, mcp_tools=0, window=200_000)
    assert len(calls) == 1


def test_run_scans_project_memory_and_plugin_command(tmp_path):
    proj = tmp_path / "projects" / "-proj"
    (proj).mkdir(parents=True)
    (proj / "CLAUDE.md").write_text("project memory words here")
    (proj / "memory").mkdir()
    (proj / "memory" / "note.md").write_text("some memory content")
    cache = tmp_path / "plugins" / "cache" / "mp" / "pl" / "1.0.0"
    (cache / "commands").mkdir(parents=True)
    (cache / "commands" / "do.md").write_text(
        "---\nname: do\ndescription: d\n---\nbody words"
    )
    (cache / "skills" / "s").mkdir(parents=True)
    (cache / "skills" / "s" / "SKILL.md").write_text(
        "---\nname: s\ndescription: d\n---\nbody"
    )
    (tmp_path / "plugins" / "installed_plugins.json").write_text(
        json.dumps({"plugins": {"pl@mp": [{"version": "1.0.0"}]}})
    )

    labels = [c["label"] for c in audit_context.run(tmp_path, 0, 200_000)["components"]]
    assert any("-proj/CLAUDE.md" in label for label in labels)
    assert any("-proj/memory/note.md" in label for label in labels)
    assert "pl:do" in labels  # plugin command snippet
    assert "pl:s" in labels  # plugin skill snippet


def test_empty_config_is_clean(tmp_path):
    res = audit_context.run(tmp_path, mcp_tools=0, window=200_000)
    assert res["components"] == []
    assert res["totals"]["loaded_overhead"] == 0
    assert res["pct_of_window"] == 0.0


def test_unclosed_fence_counts_words_as_frontmatter_not_zero(tmp_path):
    p = tmp_path / "SKILL.md"
    p.write_text("---\nname: foo\ndescription: a b c d\n")  # no closing ---

    frontmatter_words, body_words = audit_context._split_frontmatter(p)

    assert frontmatter_words > 0, (
        "malformed (unclosed-fence) file must not be silently zeroed; "
        "its words must count toward always-loaded budget"
    )
    assert body_words == 0, (
        "unclosed fence absorbs entire file as frontmatter; body must be zero"
    )
    assert frontmatter_words == len(p.read_text().split()), (
        "no words must be dropped: every word in the file counts toward always-loaded overhead"
    )


def test_closed_fence_splits_frontmatter_from_body(tmp_path):
    # control for the over-count fix: a well-formed file must still split so the
    # body is not folded into frontmatter (kills an all-frontmatter shortcut).
    good = tmp_path / "good.md"
    good.write_text(
        "---\nname: foo\ndescription: a b c\n---\nbody word one two three\n"
    )
    assert audit_context._split_frontmatter(good) == (6, 5)


def test_components_are_listed_largest_first(tmp_path):
    (tmp_path / "CLAUDE.md").write_text(" ".join(["w"] * 10))
    _skill(tmp_path / "skills", "foo", desc_words=20, body_words=300)

    res = audit_context.run(tmp_path, mcp_tools=2, window=200_000)

    # The scan meets them in another order: CLAUDE.md, snippet, body, MCP.
    assert [(c["label"], c["tokens"]) for c in res["components"]] == [
        ("skill:foo (body)", 390),
        ("MCP tool names (2)", 100),
        ("skill:foo", 30),
        ("~/.claude/CLAUDE.md", 13),
    ]


def _config_with_neighbour(config: Path) -> Path:
    # a project CLAUDE.md shares the basename and must be unaffected
    proj = config / "projects" / "-proj"
    proj.mkdir(parents=True)
    (proj / "CLAUDE.md").write_text("project memory words here")
    return config / "CLAUDE.md"


def _record_opens(monkeypatch, target: Path, refuse: bool = False) -> list:
    """Record every open of target for reading, by path or through an os.open descriptor.

    A bare os.open is not recorded: os.fstat needs its descriptor. With refuse, fail the
    recorded open instead of blocking.
    """
    opened = []
    descriptors = set()
    real_open = io.open
    real_os_open = os.open

    def os_spy(file, *args, **kwargs):
        fd = real_os_open(file, *args, **kwargs)
        descriptors.discard(fd)  # a closed descriptor's number is used again
        if os.fsdecode(file) == str(target):
            descriptors.add(fd)
        return fd

    def spy(file, *args, **kwargs):
        is_fd = isinstance(file, int)
        if file in descriptors if is_fd else os.fsdecode(file) == str(target):
            opened.append(file)
            if refuse:
                raise OSError(errno.EIO, "test refuses to open this path")
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(os, "open", os_spy)
    monkeypatch.setattr(io, "open", spy)  # os.fdopen calls it too
    monkeypatch.setattr(builtins, "open", spy)
    # Python 3.10 only: Path.open keeps the io.open that it saw at import time.
    if sys.version_info[:2] == (3, 10):
        monkeypatch.setattr("pathlib._NormalAccessor.open", staticmethod(spy))
    return opened


def _fail_stat(monkeypatch, target: Path, code: int) -> None:
    """Fail os.fstat on a descriptor of target.

    os.stat by path still works: its failure is recorded elsewhere and would hide a lost skip.
    """
    identity = os.stat(target)
    real_fstat = os.fstat

    def fstat(fd):
        info = real_fstat(fd)
        if os.path.samestat(info, identity):
            raise OSError(code, os.strerror(code))  # errno picks the subclass
        return info

    monkeypatch.setattr(os, "fstat", fstat)


def _is_skipped(res: dict, path: Path) -> bool:
    return str(path) in res["skipped"]  # entries are full path strings


def _assert_skipped_unopened(config: Path, baseline: dict, opened: list) -> None:
    res = audit_context.run(config, mcp_tools=3, window=200_000)

    assert _is_skipped(res, config / "CLAUDE.md")
    assert not _is_skipped(res, config / "projects" / "-proj" / "CLAUDE.md")
    assert res["components"] == baseline["components"]
    assert res["totals"] == baseline["totals"]
    assert opened == []


@pytest.mark.parametrize("code", [errno.EACCES, errno.EIO])
def test_claude_md_with_failing_stat_is_skipped_and_not_opened(
    tmp_path, monkeypatch, code
):
    target = _config_with_neighbour(tmp_path)
    baseline = audit_context.run(tmp_path, mcp_tools=3, window=200_000)
    target.write_text("alpha beta gamma")
    _fail_stat(monkeypatch, target, code)
    opened = _record_opens(monkeypatch, target)

    _assert_skipped_unopened(tmp_path, baseline, opened)


def test_claude_md_directory_is_skipped_and_not_opened(tmp_path, monkeypatch):
    target = _config_with_neighbour(tmp_path)
    baseline = audit_context.run(tmp_path, mcp_tools=3, window=200_000)
    target.mkdir()
    opened = _record_opens(monkeypatch, target)

    _assert_skipped_unopened(tmp_path, baseline, opened)


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="os.mkfifo unavailable")
def test_claude_md_fifo_is_skipped_and_not_opened(tmp_path, monkeypatch):
    target = _config_with_neighbour(tmp_path)
    baseline = audit_context.run(tmp_path, mcp_tools=3, window=200_000)
    os.mkfifo(target)
    opened = _record_opens(monkeypatch, target, refuse=True)

    def on_alarm(signum, frame):
        pytest.fail("audit blocked on the FIFO")

    previous = signal.signal(signal.SIGALRM, on_alarm)  # covers opens below io.open
    signal.alarm(10)
    try:
        _assert_skipped_unopened(tmp_path, baseline, opened)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


@pytest.mark.parametrize("code", [errno.ENOENT, errno.ENOTDIR])
def test_claude_md_reported_missing_by_stat_is_silent(tmp_path, monkeypatch, code):
    target = _config_with_neighbour(tmp_path)
    baseline = audit_context.run(tmp_path, mcp_tools=3, window=200_000)
    target.write_text("alpha beta gamma")
    _fail_access(monkeypatch, target, code)  # os.open reports a missing file first
    opened = _record_opens(monkeypatch, target)

    res = audit_context.run(tmp_path, mcp_tools=3, window=200_000)

    assert not _is_skipped(res, target)
    assert res["components"] == baseline["components"]
    assert opened == []


@pytest.mark.parametrize("link_to", [None, "absent.md", "plain-file/child"])
def test_absent_or_dangling_claude_md_is_silent(tmp_path, link_to):
    target = _config_with_neighbour(tmp_path)
    (tmp_path / "plain-file").write_text("x")
    baseline = audit_context.run(tmp_path, mcp_tools=3, window=200_000)
    if link_to is not None:
        target.symlink_to(tmp_path / link_to)

    res = audit_context.run(tmp_path, mcp_tools=3, window=200_000)

    assert not _is_skipped(res, target)
    assert res["components"] == baseline["components"]


def test_claude_md_linked_to_a_regular_file_counts_like_a_plain_file(tmp_path):
    config = tmp_path / "config"
    target = _config_with_neighbour(config)
    target.write_text(" ".join(["word"] * 70))
    plain = audit_context.run(config, mcp_tools=3, window=200_000)
    target.rename(tmp_path / "AGENTS.md")
    target.symlink_to(tmp_path / "AGENTS.md")

    linked = audit_context.run(config, mcp_tools=3, window=200_000)

    tokens = {c["label"]: c["tokens"] for c in linked["components"]}
    assert tokens["~/.claude/CLAUDE.md"] == 91
    assert linked == plain


@pytest.mark.parametrize("words, tokens", [(30, 39), (900, 1170)])
def test_regular_claude_md_is_read_once_and_counted(
    tmp_path, monkeypatch, words, tokens
):
    target = _config_with_neighbour(tmp_path)
    baseline = audit_context.run(tmp_path, mcp_tools=3, window=200_000)
    target.write_text(" ".join(["word"] * words))
    opened = _record_opens(monkeypatch, target)

    res = audit_context.run(tmp_path, mcp_tools=3, window=200_000)

    added = [c for c in res["components"] if c not in baseline["components"]]
    assert len(added) == 1
    assert len(res["components"]) == len(baseline["components"]) + 1
    assert added[0]["classification"] == "always_loaded"
    assert added[0]["tokens"] == tokens  # scales with the file, not a constant
    assert res["totals"]["loaded_overhead"] == (
        baseline["totals"]["loaded_overhead"] + added[0]["tokens"]
    )
    assert not _is_skipped(res, target)
    assert len(opened) == 1


# 4000 MCP names cost 200_000 tokens: 100% of a 200K window, 50% of 400K, 20% of 1M.
_MCP_TOOLS = 4000

# Model ids whose windows differ from each other and from the 400K of no model.
_SMALL = "claude-opus-4-6"  # 200K
_LARGE = "claude-opus-4-6[1m]"  # 1M
_LARGE_JSON = json.dumps({"model": _LARGE})


def _assert_window(res: dict, window: int, skipped: list[Path]) -> None:
    assert res["window"] == window
    assert res["totals"]["loaded_overhead"] == 200_000
    assert res["pct_of_window"] == round(100 * 200_000 / window, 1)
    assert res["skipped"] == [str(path) for path in skipped]


@pytest.mark.parametrize(
    "settings, window",
    [
        ({"model": "opus[1m]"}, 400_000),
        ({"env": {}, "model": "claude-sonnet-4-5[1m]", "x": "opus"}, 1_000_000),
        ({"model": "sonnet[1m]"}, 400_000),
        ({"model": "[1m]opus"}, 1_000_000),
        ({"model": "opus[1m]-x"}, 1_000_000),
        ({"model": "opus"}, 400_000),
        ({"model": _SMALL}, 200_000),
        ({"model": "claude-opus-1m"}, 400_000),
        ({"model": "opus[1m"}, 1_000_000),
        ({"model": "opus[11m]"}, 1_000_000),
        ({"model": ""}, 400_000),
        ({"model": None}, 400_000),
        ({"model": ["[1m]"]}, 400_000),
        ({"model": {"[1m]": "[1m]"}}, 400_000),
        ({"model": "opus", "fallbackModel": "opus[1m]"}, 400_000),
        ({"model": "opus", "fallbackModel": _SMALL}, 400_000),
        ({"env": {"model": "opus[1m]"}}, 400_000),
        ({"env": {"model": _SMALL}}, 400_000),
        ({}, 400_000),
    ],
)
def test_window_follows_the_top_level_model(tmp_path, settings, window):
    (tmp_path / "settings.json").write_text(json.dumps(settings))

    _assert_window(audit_context.run(tmp_path, _MCP_TOOLS), window, [])


@pytest.mark.parametrize("model", ["opus[1m]", "opus"])
@pytest.mark.parametrize("window", [200_000, 500_000, 1_000_000])
def test_explicit_window_wins_over_the_model(tmp_path, model, window):
    (tmp_path / "settings.json").write_text(json.dumps({"model": model}))

    _assert_window(audit_context.run(tmp_path, _MCP_TOOLS, window), window, [])


def test_any_custom_model_name_gets_the_large_window(tmp_path):
    name = uuid.uuid4().hex  # unknown to every list of model names
    settings = tmp_path / "settings.json"

    settings.write_text(json.dumps({"model": f"{name}[1m]"}))
    _assert_window(audit_context.run(tmp_path, _MCP_TOOLS), 1_000_000, [])

    settings.write_text(json.dumps({"model": name}))
    _assert_window(audit_context.run(tmp_path, _MCP_TOOLS), 1_000_000, [])


_break_settings = pytest.mark.parametrize(
    "break_it",
    [
        pytest.param(lambda path: path.write_text("not json"), id="malformed"),
        pytest.param(lambda path: path.write_text("[]"), id="non-object"),
        pytest.param(lambda path: path.mkdir(), id="directory"),
        pytest.param(lambda path: path.write_bytes(b"{}".ljust(5_000_001)), id="large"),
    ],
)


@_break_settings
@pytest.mark.parametrize("window", [200_000, 500_000, 1_000_000])
def test_explicit_window_wins_over_bad_settings(tmp_path, break_it, window):
    break_it(tmp_path / "settings.json")

    # The file is not read, so it is not listed as skipped either.
    _assert_window(audit_context.run(tmp_path, _MCP_TOOLS, window), window, [])


def _fail_access(monkeypatch, target: Path, code: int) -> None:
    """Fail each stat and each open of target, whichever call the audit uses."""

    def guard(real):
        def call(file, *args, **kwargs):
            if not isinstance(file, int) and os.fsdecode(file) == str(target):
                raise OSError(code, os.strerror(code), str(target))
            return real(file, *args, **kwargs)

        return call

    guarded_open = guard(io.open)
    monkeypatch.setattr(Path, "stat", guard(Path.stat))
    monkeypatch.setattr(os, "stat", guard(os.stat))
    monkeypatch.setattr(os, "open", guard(os.open))
    monkeypatch.setattr(io, "open", guarded_open)
    monkeypatch.setattr(builtins, "open", guarded_open)
    # Python 3.10 only: see _record_opens.
    if sys.version_info[:2] == (3, 10):
        monkeypatch.setattr(
            "pathlib._NormalAccessor.open", staticmethod(guarded_open)
        )


@pytest.mark.parametrize(
    "code, is_skipped",
    [
        (errno.EACCES, True),
        (errno.EIO, True),
        (errno.ENOENT, False),
        (errno.ENOTDIR, False),
    ],
)
def test_settings_access_failure_is_skipped_unless_missing(
    tmp_path, monkeypatch, code, is_skipped
):
    settings = tmp_path / "settings.json"
    settings.write_text(_LARGE_JSON)
    _fail_access(monkeypatch, settings, code)

    res = audit_context.run(tmp_path, _MCP_TOOLS)

    _assert_window(res, 400_000, [settings] if is_skipped else [])


def test_explicit_window_never_touches_failing_settings(tmp_path, monkeypatch):
    settings = tmp_path / "settings.json"
    settings.write_text('{"model": "opus[1m]"}')
    _fail_access(monkeypatch, settings, errno.EIO)

    _assert_window(audit_context.run(tmp_path, _MCP_TOOLS, 500_000), 500_000, [])


def test_settings_link_loop_is_skipped_with_the_default_window(tmp_path):
    settings = tmp_path / "settings.json"
    settings.symlink_to(settings)  # a real stat failure (ELOOP), not a missing file

    _assert_window(audit_context.run(tmp_path, _MCP_TOOLS), 400_000, [settings])


@pytest.mark.parametrize("exists, window", [(True, 1_000_000), (False, 400_000)])
def test_settings_link_is_followed_and_silent_when_dangling(tmp_path, exists, window):
    config = tmp_path / "config"
    config.mkdir()
    real = tmp_path / "shared.json"
    if exists:
        real.write_text(_LARGE_JSON)
    (config / "settings.json").symlink_to(real)

    _assert_window(audit_context.run(config, _MCP_TOOLS), window, [])


def test_missing_settings_gives_the_default_window_silently(tmp_path):
    _assert_window(audit_context.run(tmp_path, _MCP_TOOLS), 400_000, [])


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(b"", id="empty"),
        pytest.param(b'{"model": "claude-opus-4-6[1m]"', id="truncated"),
        pytest.param(b'{"model": "claude-opus-4-6[1m]\xff"}', id="invalid-utf8"),
        pytest.param(
            _LARGE_JSON[:-1].encode() + b', "x": ' + b"[" * 200_000 + b"]" * 200_000 + b"}",
            id="deeply-nested",
        ),
        pytest.param(b'["model", "[1m]"]', id="array"),
        pytest.param(b'"model [1m]"', id="string"),
        pytest.param(b"null", id="null"),
    ],
)
def test_malformed_settings_is_skipped_with_the_default_window(tmp_path, content):
    settings = tmp_path / "settings.json"
    settings.write_bytes(content)

    _assert_window(audit_context.run(tmp_path, _MCP_TOOLS), 400_000, [settings])


@pytest.mark.skipif(
    not hasattr(os, "geteuid") or os.geteuid() == 0,
    reason="file modes do not stop this user from reading",
)
def test_unreadable_settings_is_skipped_with_the_default_window(tmp_path):
    settings = tmp_path / "settings.json"
    settings.write_text(_LARGE_JSON)
    settings.chmod(0)

    _assert_window(audit_context.run(tmp_path, _MCP_TOOLS), 400_000, [settings])


def test_settings_directory_is_skipped_with_the_default_window(tmp_path):
    settings = tmp_path / "settings.json"
    settings.mkdir()

    _assert_window(audit_context.run(tmp_path, _MCP_TOOLS), 400_000, [settings])


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="os.mkfifo unavailable")
def test_settings_fifo_is_skipped_without_blocking(tmp_path):
    settings = tmp_path / "settings.json"
    os.mkfifo(settings)

    def on_alarm(signum, frame):
        pytest.fail("audit blocked on the FIFO")

    previous = signal.signal(signal.SIGALRM, on_alarm)
    signal.alarm(10)
    try:
        res = audit_context.run(tmp_path, _MCP_TOOLS)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)

    _assert_window(res, 400_000, [settings])


@pytest.mark.parametrize(
    "size, window, is_skipped",
    [(5_000_000, 1_000_000, False), (5_000_001, 400_000, True)],
)
def test_settings_is_read_up_to_the_size_limit(tmp_path, size, window, is_skipped):
    settings = tmp_path / "settings.json"
    settings.write_text(_LARGE_JSON.ljust(size))  # valid JSON at any size

    res = audit_context.run(tmp_path, _MCP_TOOLS)

    assert audit_context.MAX_INPUT_BYTES == 5_000_000
    _assert_window(res, window, [settings] if is_skipped else [])


def test_oversize_settings_is_not_loaded_into_memory(tmp_path):
    settings = tmp_path / "settings.json"
    with settings.open("wb") as file:
        file.truncate(100_000_000)  # sparse: takes almost no disk space

    tracemalloc.start()
    try:
        res = audit_context.run(tmp_path, _MCP_TOOLS)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    _assert_window(res, 400_000, [settings])
    assert peak < 20_000_000  # room for a capped 5 MB read, not for the whole file


def test_skipped_settings_shares_the_list_with_other_skipped_files(tmp_path):
    (tmp_path / "settings.json").write_text("not json")
    (tmp_path / "CLAUDE.md").mkdir()

    res = audit_context.run(tmp_path, _MCP_TOOLS)

    assert sorted(res["skipped"]) == [
        str(tmp_path / "CLAUDE.md"),
        str(tmp_path / "settings.json"),
    ]


@pytest.mark.parametrize("window", [None, 500_000])
def test_note_says_settings_is_read_only_for_the_window(tmp_path, window):
    res = audit_context.run(tmp_path, _MCP_TOOLS, window)

    assert "settings.json is read only for the model's window" in res["note"]


@pytest.mark.parametrize(
    "model, flag, window",
    [
        ("opus[1m]", [], 400_000),
        ("opus", [], 400_000),
        (_SMALL, [], 200_000),
        (_LARGE, [], 1_000_000),
        ("opus[1m]", ["--context-window", "500000"], 500_000),
        ("opus", ["--context-window", "500000"], 500_000),
        ("opus[1m]", ["--context-window", "200000"], 200_000),
    ],
)
def test_cli_window_follows_the_model_unless_flagged(
    tmp_path, monkeypatch, capsys, model, flag, window
):
    (tmp_path / "settings.json").write_text(json.dumps({"model": model}))
    monkeypatch.chdir(tmp_path)  # a project without settings of its own

    _assert_window(_run_main(monkeypatch, capsys, tmp_path, *flag), window, [])


def _run_main(monkeypatch, capsys, config: Path, *flags: str) -> dict:
    args = ["--config-dir", str(config), "--mcp-tools", str(_MCP_TOOLS), *flags]
    monkeypatch.setattr(sys, "argv", ["audit_context.py", *args])
    assert audit_context.main() == 0
    return json.loads(capsys.readouterr().out)


def _write_settings(tmp_path: Path, *contents: dict | None) -> tuple[Path, Path, list[Path]]:
    """Write the settings files in reading order (None: no file); return config, project, paths."""
    config, project = tmp_path / "config", tmp_path / "project"
    config.mkdir()
    (project / ".claude").mkdir(parents=True)
    paths = [
        project / ".claude" / "settings.local.json",
        project / ".claude" / "settings.json",
        config / "settings.json",
    ]
    for path, content in zip(paths, contents):
        if content is not None:
            path.write_text(json.dumps(content))
    return config, project, paths


def _env(model: str) -> dict:
    return {"env": {"ANTHROPIC_MODEL": model}}


@pytest.mark.parametrize(
    "local, shared, user, window",
    [
        ({"model": _SMALL}, {"model": _LARGE}, {"model": "opus"}, 200_000),
        ({"model": _LARGE}, {"model": _SMALL}, {"model": "opus"}, 1_000_000),
        ({"model": "opus"}, {"model": _SMALL}, {"model": _LARGE}, 400_000),
        (None, {"model": _SMALL}, {"model": _LARGE}, 200_000),
        (None, {"model": _LARGE}, {"model": _SMALL}, 1_000_000),
        (None, None, {"model": _SMALL}, 200_000),
        ({}, {"model": ""}, {"model": _LARGE}, 1_000_000),
        (None, None, None, 400_000),
        # env.ANTHROPIC_MODEL of any file comes before model of any file
        ({"model": _LARGE}, None, _env(_SMALL), 200_000),
        ({"model": _SMALL}, _env(_LARGE), _env(_SMALL), 1_000_000),
        ({**_env(_SMALL), "model": _LARGE}, _env(_LARGE), None, 200_000),
        ({**_env(""), "model": _LARGE}, None, _env(_SMALL), 200_000),
        ({"model": _LARGE}, None, {"env": {"ANTHROPIC_MODEL_X": _SMALL}}, 1_000_000),
        ({"model": _LARGE}, None, {"ANTHROPIC_MODEL": _SMALL}, 1_000_000),
    ],
)
def test_window_follows_the_first_model_of_the_settings_files(
    tmp_path, local, shared, user, window
):
    config, project, _ = _write_settings(tmp_path, local, shared, user)

    _assert_window(audit_context.run(config, _MCP_TOOLS, project_dir=project), window, [])


@pytest.mark.parametrize(
    "variable, model, window",
    [
        ("ANTHROPIC_MODEL", _SMALL, 200_000),
        ("ANTHROPIC_MODEL", _LARGE, 1_000_000),
        ("ANTHROPIC_MODEL", "", 400_000),
        ("ANTHROPIC_MODEL_X", _SMALL, 400_000),
    ],
)
def test_environment_variable_wins_over_every_settings_file(
    tmp_path, monkeypatch, variable, model, window
):
    config, project, _ = _write_settings(tmp_path, *[_env("opus")] * 3)
    monkeypatch.setenv(variable, model)

    _assert_window(audit_context.run(config, _MCP_TOOLS, project_dir=project), window, [])


def test_project_settings_are_ignored_without_a_project_dir(tmp_path, monkeypatch):
    config, project, paths = _write_settings(
        tmp_path, None, {"model": _SMALL}, {"model": _LARGE}
    )
    paths[0].write_text("not json")
    monkeypatch.chdir(project)

    _assert_window(audit_context.run(config, _MCP_TOOLS), 1_000_000, [])


def test_project_without_a_settings_folder_is_silent(tmp_path):
    (tmp_path / "settings.json").write_text(_LARGE_JSON)

    res = audit_context.run(tmp_path, _MCP_TOOLS, project_dir=tmp_path / "project")

    _assert_window(res, 1_000_000, [])


@_break_settings
@pytest.mark.parametrize("broken", [0, 1, 2])
def test_one_unusable_settings_file_is_skipped_and_the_others_decide(
    tmp_path, break_it, broken
):
    contents = [{"model": _SMALL}] * 3
    contents[broken] = None
    config, project, paths = _write_settings(tmp_path, *contents)
    break_it(paths[broken])

    res = audit_context.run(config, _MCP_TOOLS, project_dir=project)

    _assert_window(res, 200_000, [paths[broken]])


@pytest.mark.parametrize("code, is_skipped", [(errno.EACCES, True), (errno.ENOENT, False)])
@pytest.mark.parametrize("failing", [0, 1])
def test_project_settings_access_failure_is_skipped_unless_missing(
    tmp_path, monkeypatch, code, is_skipped, failing
):
    contents = [{"model": _SMALL}] * 3
    contents[failing] = {"model": _LARGE}
    config, project, paths = _write_settings(tmp_path, *contents)
    _fail_access(monkeypatch, paths[failing], code)

    res = audit_context.run(config, _MCP_TOOLS, project_dir=project)

    _assert_window(res, 200_000, [paths[failing]] if is_skipped else [])


@pytest.mark.parametrize("model, window", [("", 400_000), (_SMALL, 200_000)])
def test_every_unusable_settings_file_is_listed(tmp_path, monkeypatch, model, window):
    config, project, paths = _write_settings(tmp_path)
    for path in paths:
        path.write_text("not json")
    monkeypatch.setenv("ANTHROPIC_MODEL", model)  # it decides, the files are still read

    res = audit_context.run(config, _MCP_TOOLS, project_dir=project)

    assert res["window"] == window
    assert sorted(res["skipped"]) == sorted(str(path) for path in paths)


def test_explicit_window_reads_no_settings_file(tmp_path, monkeypatch):
    config, project, paths = _write_settings(tmp_path, *[_env(_SMALL)] * 3)
    monkeypatch.setenv("ANTHROPIC_MODEL", _LARGE)
    opened = [_record_opens(monkeypatch, path) for path in paths]

    res = audit_context.run(config, _MCP_TOOLS, 500_000, project)

    _assert_window(res, 500_000, [])
    assert opened == [[], [], []]

    audit_context.run(config, _MCP_TOOLS, project_dir=project)
    assert all(opened)  # control: the recorder sees the reads


@pytest.mark.parametrize("model, window", [(_SMALL, 200_000), (_LARGE, 1_000_000)])
@pytest.mark.parametrize("is_flagged", [True, False])
def test_cli_project_is_the_flag_or_the_current_folder(
    tmp_path, monkeypatch, capsys, model, window, is_flagged
):
    config, project, _ = _write_settings(tmp_path, {"model": model}, None, {"model": "opus"})
    other = tmp_path / "other"
    (other / ".claude").mkdir(parents=True)
    (other / ".claude" / "settings.json").write_text(json.dumps(_env("opus")))
    monkeypatch.chdir(other if is_flagged else project)
    flags = ["--project-dir", str(project)] if is_flagged else []

    _assert_window(_run_main(monkeypatch, capsys, config, *flags), window, [])


def test_help_names_no_fixed_window(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["audit_context.py", "--help"])

    with pytest.raises(SystemExit) as stop:
        audit_context.main()

    text = capsys.readouterr().out
    assert stop.value.code == 0
    assert "--context-window" in text and "--project-dir" in text
    assert "1000000" not in text and "200000" not in text
