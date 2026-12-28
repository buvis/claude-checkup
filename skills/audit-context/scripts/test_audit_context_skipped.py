"""Tests for audit_context: components that exist but cannot be read are listed, not zeroed."""

import errno
import json
import os
from pathlib import Path

import audit_context
import pytest


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def _doc(path: Path, body_words: int) -> Path:
    body = " ".join(["body"] * body_words)
    return _write(path, f"---\nname: n\ndescription: some words here\n---\n{body}")


def _directory(path: Path) -> Path:
    path.mkdir(parents=True)
    return path


def _loop(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(path)
    return path


def _dangling(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(path.parent / "gone.md")
    return path


def _install(config: Path, versions: dict) -> None:
    plugins = {name: [{"version": version}] for name, version in versions.items()}
    _write(config / "plugins" / "installed_plugins.json", json.dumps({"plugins": plugins}))


def _fail_reads(monkeypatch, errors: dict) -> None:
    """Make every way of opening the given paths raise the mapped error."""
    for name in ("open", "read_text", "read_bytes"):
        real = getattr(Path, name)

        def guarded(self, *args, _real=real, **kwargs):
            if self in errors:
                raise errors[self]
            return _real(self, *args, **kwargs)

        monkeypatch.setattr(Path, name, guarded)

    for name, real in (("builtins.open", open), ("os.open", os.open)):

        def guarded_open(file, *args, _real=real, **kwargs):
            if not isinstance(file, int) and Path(os.fsdecode(file)) in errors:
                raise errors[Path(os.fsdecode(file))]
            return _real(file, *args, **kwargs)

        monkeypatch.setattr(name, guarded_open)


def _healthy_tree(config: Path) -> Path:
    """One readable component of each kind; returns the active plugin version directory."""
    _write(config / "CLAUDE.md", "global memory words")
    _write(config / "projects" / "p" / "CLAUDE.md", "project words in here")
    _write(config / "projects" / "p" / "memory" / "m-2.md", "a remembered fact or two")
    _doc(config / "skills" / "x-2" / "SKILL.md", 40)
    version = config / "plugins" / "cache" / "official" / "pl" / "1.0.0"
    _doc(version / "agents" / "a-2.md", 30)
    _doc(version / "commands" / "c-2.md", 20)
    _doc(version / "skills" / "s-2" / "SKILL.md", 10)
    _install(config, {"pl@official": "1.0.0"})
    return version


def _run(config: Path) -> dict:
    return audit_context.run(config, mcp_tools=3, window=100_000)


def _labels(report: dict) -> set:
    return {c["label"] for c in report["components"]}


PLUGIN = "plugins/cache/official/pl/1.0.0"


@pytest.mark.parametrize("break_it, relative", [
    (_directory, "skills/x/SKILL.md"),
    (_directory, "projects/p/memory/m.md"),
    (_directory, f"{PLUGIN}/agents/a.md"),
    (_directory, f"{PLUGIN}/commands/c.md"),
    (_directory, f"{PLUGIN}/skills/s/SKILL.md"),
    (_loop, "projects/p/memory/m.md"),
    (_loop, f"{PLUGIN}/agents/a.md"),
    (_directory, "projects/q/CLAUDE.md"),
    (_directory, "skills/deploy-helper/SKILL.md"),
    (_directory, "projects/-Users-me-repo/memory/notes.md"),
    (_directory, f"{PLUGIN}/agents/code-reviewer.md"),
])
def test_unreadable_component_is_listed_and_changes_nothing_else(tmp_path, break_it, relative):
    _healthy_tree(tmp_path)
    before = _run(tmp_path)
    assert before["skipped"] == []
    assert len(before["components"]) >= 7  # control: the healthy siblings are scanned

    broken = break_it(tmp_path / relative)

    # Same components, totals and percentage: no 0-token entry, no healthy sibling lost.
    assert _run(tmp_path) == {**before, "skipped": [str(broken)]}


def test_every_unreadable_component_is_listed_without_a_cap(tmp_path, monkeypatch):
    version = _healthy_tree(tmp_path)
    healthy = _run(tmp_path)
    other = tmp_path / "plugins" / "cache" / "market" / "other" / "2.3.4"
    _install(tmp_path, {"pl@official": "1.0.0", "other@market": "2.3.4"})
    denied = [
        _doc(tmp_path / "skills" / "x" / "SKILL.md", 5),
        _doc(tmp_path / "skills" / "y" / "SKILL.md", 6),
        _write(tmp_path / "projects" / "q" / "CLAUDE.md", "other project"),
        _write(tmp_path / "projects" / "p" / "memory" / "m.md", "first note"),
        _write(tmp_path / "projects" / "q" / "memory" / "m.md", "same name, other project"),
        _doc(version / "agents" / "a.md", 7),
        _doc(version / "agents" / "b.md", 8),
        _doc(version / "commands" / "c.md", 9),
        _doc(other / "skills" / "s" / "SKILL.md", 11),
        _doc(tmp_path / "skills" / "deploy-helper" / "SKILL.md", 12),
        _doc(version / "agents" / "code-reviewer.md", 13),
    ]
    repo_memory = tmp_path / "projects" / "-Users-me-repo" / "memory"
    denied += [_write(repo_memory / f"note-{n}.md", "a repo note") for n in range(60)]
    readable = _run(tmp_path)
    assert readable["skipped"] == []
    assert {"skill:x", "skill:y", "pl:a", "pl:b", "pl:c", "other:s", "skill:deploy-helper",
            "pl:code-reviewer", "-Users-me-repo/memory/note-59.md"} <= _labels(readable)

    _fail_reads(monkeypatch, {p: PermissionError(13, "Permission denied") for p in denied})
    report = _run(tmp_path)

    assert sorted(report["skipped"]) == sorted(str(p) for p in denied)
    assert _labels(report) == _labels(healthy)
    assert report["totals"] == healthy["totals"]


def test_unreadable_global_memory_file_is_listed(tmp_path, monkeypatch):
    _healthy_tree(tmp_path)
    target = tmp_path / "CLAUDE.md"
    assert "~/.claude/CLAUDE.md" in _labels(_run(tmp_path))

    _fail_reads(monkeypatch, {target: PermissionError(13, "Permission denied")})
    report = _run(tmp_path)

    assert report["skipped"] == [str(target)]
    assert "~/.claude/CLAUDE.md" not in _labels(report)
    assert "p/CLAUDE.md" in _labels(report)  # same file name, readable


@pytest.mark.parametrize("break_it, listed", [(_directory, True), (_loop, True), (_dangling, False)])
def test_global_memory_path_that_is_not_a_file_is_listed_unless_missing(tmp_path, break_it, listed):
    target = break_it(tmp_path / "CLAUDE.md")

    report = _run(tmp_path)

    assert report["skipped"] == ([str(target)] if listed else [])
    assert "~/.claude/CLAUDE.md" not in _labels(report)


def test_io_error_is_reported_not_treated_as_missing(tmp_path, monkeypatch):
    _healthy_tree(tmp_path)
    skill = _doc(tmp_path / "skills" / "x" / "SKILL.md", 5)
    note = _write(tmp_path / "projects" / "p" / "memory" / "m.md", "a note")

    _fail_reads(monkeypatch, {p: OSError(5, "Input/output error") for p in (skill, note)})
    report = _run(tmp_path)

    assert sorted(report["skipped"]) == sorted([str(skill), str(note)])
    assert not {"skill:x", "skill:x (body)", "p/memory/m.md"} & _labels(report)


def test_dangling_symlinks_stay_silent(tmp_path):
    version = _healthy_tree(tmp_path)
    before = _run(tmp_path)
    _dangling(tmp_path / "projects" / "p" / "memory" / "m.md")
    _dangling(tmp_path / "skills" / "x" / "SKILL.md")
    _dangling(version / "agents" / "a.md")

    report = _run(tmp_path)

    assert report["skipped"] == []
    assert report["totals"] == before["totals"]


def test_empty_config_reports_an_empty_skipped_list(tmp_path):
    assert audit_context.run(tmp_path, mcp_tools=0, window=200_000)["skipped"] == []


def test_invalid_utf8_is_still_estimated_not_skipped(tmp_path):
    note = _write(tmp_path / "projects" / "p" / "memory" / "m.md", "")
    note.write_bytes(b"\xff\xfe bad bytes " * 40)
    skill = _write(tmp_path / "skills" / "x" / "SKILL.md", "")
    skill.write_bytes(b"---\nname: x\ndescription: \xff\xfe d\n---\n" + b"\xff word " * 40)

    report = _run(tmp_path)

    assert report["skipped"] == []
    tokens = {c["label"]: c["tokens"] for c in report["components"]}
    assert tokens["p/memory/m.md"] == 156  # 120 words
    assert tokens["skill:x"] == 6  # 5 words
    assert tokens["skill:x (body)"] == 104  # 80 words


def test_healthy_components_keep_their_exact_cost_and_class(tmp_path):
    _healthy_tree(tmp_path)

    report = _run(tmp_path)

    found = {c["label"]: (c["kind"], c["classification"], c["tokens"])
             for c in report["components"]}
    assert found == {
        "~/.claude/CLAUDE.md": ("memory", "always_loaded", 4),
        "p/CLAUDE.md": ("memory", "always_loaded", 5),
        "p/memory/m-2.md": ("memory", "always_loaded", 6),
        "skill:x-2": ("user-skill", "always_loaded", 8),
        "skill:x-2 (body)": ("user-skill", "on_demand", 52),
        "pl:a-2": ("plugin-agent", "hidden_tax", 8),
        "pl:a-2 (body)": ("plugin-agent", "on_demand", 39),
        "pl:c-2": ("plugin-command", "always_loaded", 8),
        "pl:c-2 (body)": ("plugin-command", "on_demand", 26),
        "pl:s-2": ("plugin-skill", "always_loaded", 8),
        "pl:s-2 (body)": ("plugin-skill", "on_demand", 13),
        "MCP tool names (3)": ("mcp", "always_loaded", 150),
    }
    # The hidden tax is part of the loaded overhead: 189 + 8.
    assert report["totals"] == {
        "always_loaded": 189, "hidden_tax": 8, "on_demand": 130, "loaded_overhead": 197}
    assert report["pct_of_window"] == 0.2


def test_unreadable_file_in_inactive_plugin_version_is_not_listed(tmp_path):
    active = _healthy_tree(tmp_path)
    _directory(active.parent / "1.0.0-old" / "agents" / "a.md")
    broken = _directory(active / "agents" / "a.md")

    assert _run(tmp_path)["skipped"] == [str(broken)]


@pytest.mark.parametrize("read, text, expected", [
    (audit_context._counts, "one two three", (13, 3)),
    (audit_context._counts, "four", (4, 1)),
    (audit_context._counts, "", (0, 0)),
    (audit_context._split_frontmatter, "", (0, 0)),
    (audit_context._split_frontmatter, "one two three", (0, 3)),
])
def test_readable_file_is_counted(tmp_path, read, text, expected):
    assert read(_write(tmp_path / "f.md", text)) == expected


@pytest.mark.parametrize("read", [audit_context._counts, audit_context._split_frontmatter])
def test_only_a_missing_file_counts_as_zero(tmp_path, monkeypatch, read):
    regular = _write(tmp_path / "regular", "words")
    assert read(tmp_path / "absent.md") == (0, 0)
    assert read(_dangling(tmp_path / "dangling.md")) == (0, 0)
    assert read(regular / "child.md") == (0, 0)  # NotADirectoryError

    assert read(_directory(tmp_path / "directory.md")) is None
    assert read(_loop(tmp_path / "loop.md")) is None
    errors = {
        _write(tmp_path / f"fails-{n}.md", "words"): error for n, error in enumerate([
            PermissionError(13, "Permission denied"),
            OSError(5, "Input/output error"),
            OSError(errno.ESTALE, "Stale file handle"),
            OSError(errno.EMFILE, "Too many open files"),
            OSError(errno.ETIMEDOUT, "Operation timed out"),
            OSError("an error without an errno"),
        ])
    }
    _fail_reads(monkeypatch, errors)
    for path, error in errors.items():
        assert read(path) is None, repr(error)


def test_main_prints_skipped_paths_with_the_existing_fields(tmp_path, monkeypatch, capsys):
    config = tmp_path / ".claude"
    _healthy_tree(config)
    broken = [
        _directory(config / "skills" / "x" / "SKILL.md"),
        _directory(config / "projects" / "p" / "memory" / "m.md"),
    ]
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(config))
    monkeypatch.chdir(_directory(tmp_path / "project"))
    monkeypatch.setattr("sys.argv", [
        "audit_context.py", "--mcp-tools", "10", "--context-window", "1000000"])

    assert audit_context.main() in (0, None)
    report = json.loads(capsys.readouterr().out)

    assert sorted(report["skipped"]) == sorted(str(p) for p in broken)
    assert {"audit", "note", "components", "totals", "window", "pct_of_window"} <= set(report)
    assert report["window"] == 1_000_000
    mcp = next(c for c in report["components"] if c["kind"] == "mcp")
    assert mcp["tokens"] == 500
    assert "skill:x-2" in _labels(report)
    assert not {"skill:x", "skill:x (body)", "p/memory/m.md"} & _labels(report)


def test_config_dir_option_wins_over_the_environment(tmp_path, monkeypatch, capsys):
    chosen, other = tmp_path / "chosen", tmp_path / "other"
    _healthy_tree(chosen)
    broken = _directory(chosen / "skills" / "deploy-helper" / "SKILL.md")
    _doc(other / "skills" / "elsewhere" / "SKILL.md", 5)
    _directory(other / "skills" / "broken-elsewhere" / "SKILL.md")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(other))
    monkeypatch.chdir(_directory(tmp_path / "project"))
    monkeypatch.setattr("sys.argv", ["audit_context.py", "--config-dir", str(chosen)])

    assert audit_context.main() in (0, None)
    report = json.loads(capsys.readouterr().out)

    assert report["skipped"] == [str(broken)]
    assert {"skill:x-2", "p/CLAUDE.md", "pl:a-2"} <= _labels(report)
    assert "skill:elsewhere" not in _labels(report)
