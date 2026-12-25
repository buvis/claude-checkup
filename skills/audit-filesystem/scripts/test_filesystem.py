"""Tests for audit-filesystem checks: plugins, project orphans, memory."""

import json
import os
from datetime import datetime, timezone

import audit_filesystem
import pytest
from checks_memory import check_memory, parse_index, parse_type
from checks_plugins import check_plugins
from checks_projects import check_projects
from disk import human_size

NOW = datetime(2026, 5, 31, tzinfo=timezone.utc)


def _write(path, text=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _set_age_days(path, days):
    ts = NOW.timestamp() - days * 86400
    os.utime(path, (ts, ts))


# --- plugins ---


def test_check_plugins_flags_stale_and_orphan(tmp_path):
    cache = tmp_path / "plugins" / "cache"
    (cache / "official" / "superpowers" / "5.0.6").mkdir(parents=True)
    (cache / "official" / "superpowers" / "5.1.0").mkdir(parents=True)
    (cache / "official" / "ghost" / "1.0.0").mkdir(parents=True)
    _write(tmp_path / "plugins" / "installed_plugins.json", json.dumps(
        {"plugins": {"superpowers@official": [{"version": "5.1.0"}]}}))

    titles = [f.title for f in check_plugins(tmp_path)]
    assert any("stale cached version superpowers 5.0.6" in t for t in titles)
    assert any("orphaned plugin cache 'ghost'" in t for t in titles)


@pytest.mark.parametrize(
    "content",
    [None, "{", '{"plugins": []}', '{"plugins": {"p@m": "x"}}', '{"plugins": {"p@m": [{"version": 2}]}}'],
)
def test_check_plugins_never_suggests_deleting_on_bad_manifest(tmp_path, content):
    (tmp_path / "plugins" / "cache" / "m" / "p" / "1.0.0").mkdir(parents=True)
    if content is not None:
        _write(tmp_path / "plugins" / "installed_plugins.json", content)
    assert not any("rm -rf" in f.fix for f in check_plugins(tmp_path))


def test_check_plugins_is_silent_without_a_plugin_cache(tmp_path):
    assert check_plugins(tmp_path) == []


# --- projects ---


def test_check_projects_orphan_dormant_and_unresolved(tmp_path):
    projects = tmp_path / "projects"
    _write(projects / "-orphan" / "sessions-index.json",
           json.dumps({"entries": [{"projectPath": "/definitely/not/here/xyz"}]}))
    _write(projects / "-dorm" / "sessions-index.json",
           json.dumps({"entries": [{"projectPath": str(tmp_path), "modified": "2026-01-01T00:00:00Z"}]}))
    (projects / "-zzz-nonexistent-xyz").mkdir(parents=True)

    findings = check_projects(tmp_path, NOW)
    assert any(f.severity == "LOW" and "orphan project config" in f.title for f in findings)
    assert any(f.severity == "INFO" and "dormant project" in f.title for f in findings)
    assert any(f.severity == "INFO" and "could not be resolved" in f.title for f in findings)
    # unresolved dir must never produce a guessed deletion command
    assert not any("rm -rf" in (f.fix or "") and "nonexistent" in (f.fix or "") for f in findings)


def _project_with_stale_index(config, transcript_ages):
    pdir = config / "projects" / "-proj"
    _write(pdir / "sessions-index.json",
           json.dumps({"entries": [{"projectPath": str(config), "modified": "2026-01-01T00:00:00Z"}]}))
    for i, age in enumerate(transcript_ages):
        _write(pdir / f"s{i}.jsonl", "{}\n")
        _set_age_days(pdir / f"s{i}.jsonl", age)


@pytest.mark.parametrize("ages", [[1], [200, 2, 150]])
def test_check_projects_fresh_transcript_overrides_stale_index(tmp_path, ages):
    _project_with_stale_index(tmp_path, ages)
    assert not any("dormant project" in f.title for f in check_projects(tmp_path, NOW))


@pytest.mark.parametrize("ages", [[], [200], [200, 120, 150]])
def test_check_projects_stale_index_and_stale_transcripts_stay_dormant(tmp_path, ages):
    _project_with_stale_index(tmp_path, ages)
    findings = check_projects(tmp_path, NOW)
    assert [f.severity for f in findings if "dormant project" in f.title] == ["INFO"]


def test_check_projects_is_silent_without_any_session_date(tmp_path):
    _write(tmp_path / "projects" / "-proj" / "sessions-index.json",
           json.dumps({"entries": [{"projectPath": str(tmp_path)}]}))
    assert check_projects(tmp_path, NOW) == []


def test_check_projects_unresolvable_dir_without_transcripts_stays_info(tmp_path):
    (tmp_path / "projects" / "-zzz-nonexistent-xyz").mkdir(parents=True)
    findings = check_projects(tmp_path, NOW)
    assert [f.severity for f in findings] == ["INFO"]
    assert "source path could not be resolved" in findings[0].title


# --- memory ---


def test_parse_index_and_type():
    assert parse_index("- [Title](auth.md) — hook\n- [x](./sub/note.md)\nnot a list") == {"auth.md", "note.md"}
    assert parse_type("---\nname: x\nmetadata:\n  type: feedback\n---\nbody") == "feedback"
    assert parse_type("no frontmatter") is None


def test_check_memory_index_and_type(tmp_path):
    mem = tmp_path / "projects" / "-proj" / "memory"
    _write(mem / "MEMORY.md", "- [A](a.md) — x\n- [Gone](gone.md) — y\n")
    _write(mem / "a.md", "---\nname: a\nmetadata:\n  type: reference\n---\nbody")
    _write(mem / "b.md", "no frontmatter here")

    titles = [f.title for f in check_memory(tmp_path, NOW)]
    assert any("orphan index entry in -proj" in t and "gone.md" in t for t in titles)
    assert any("missing index entry in -proj" in t and "b.md" in t for t in titles)
    assert any("b.md: missing or unknown memory type" in t for t in titles)


def _aged_memory(config, mtype, age, transcript_ages, project="-proj"):
    mem = config / "projects" / project / "memory"
    _write(mem / "MEMORY.md", "- [Old](old.md) — x\n")
    _write(mem / "old.md", f"---\nname: old\nmetadata:\n  type: {mtype}\n---\nbody")
    _set_age_days(mem / "old.md", age)
    for i, transcript_age in enumerate(transcript_ages):
        _write(mem.parent / f"s{i}.jsonl", "{}\n")
        _set_age_days(mem.parent / f"s{i}.jsonl", transcript_age)


def _verdicts(config):
    return [(f.severity, f.title, f.fix, f.audit) for f in check_memory(config, NOW)]


@pytest.mark.parametrize("transcript_ages", [[1], [90], [200, 2, 150]])
def test_check_memory_old_project_memory_is_only_info_in_active_project(tmp_path, transcript_ages):
    _aged_memory(tmp_path, "project", 60, transcript_ages)
    assert _verdicts(tmp_path) == [
        ("INFO", "-proj/old.md: project memory is 60d old (>30d)", "", "filesystem")]


@pytest.mark.parametrize("transcript_ages", [[], [91], [200, 120, 150]])
def test_check_memory_old_project_memory_is_silent_in_dormant_project(tmp_path, transcript_ages):
    _aged_memory(tmp_path, "project", 60, transcript_ages)
    assert _verdicts(tmp_path) == []


def test_check_memory_staleness_runs_without_index(tmp_path):
    # regression: a memory dir with no MEMORY.md still gets type/staleness checks
    for project, transcript_age in (("-active", 1), ("-dormant", 200)):
        _aged_memory(tmp_path, "project", 60, [transcript_age], project)
        (tmp_path / "projects" / project / "memory" / "MEMORY.md").unlink()
    aged = [(f.severity, f.title) for f in check_memory(tmp_path, NOW) if "d old" in f.title]
    assert aged == [("INFO", "-active/old.md: project memory is 60d old (>30d)")]


@pytest.mark.parametrize(
    ("mtype", "age", "expected"),
    [
        ("project", 30, []),
        ("project", 31, ["-proj/old.md: project memory is 31d old (>30d)"]),
        ("user", 180, []),
        ("user", 181, ["-proj/old.md: user memory is 181d old (>180d)"]),
        ("feedback", 400, []),
        ("reference", 400, []),
    ],
)
def test_check_memory_age_window_depends_on_type(tmp_path, mtype, age, expected):
    _aged_memory(tmp_path, mtype, age, [1])
    assert [(f.severity, f.title) for f in check_memory(tmp_path, NOW)] == [("INFO", t) for t in expected]


@pytest.mark.parametrize(
    ("modified", "severities"),
    [("2026-05-30T00:00:00Z", ["INFO"]), ("2026-01-01T00:00:00Z", [])],
)
def test_check_memory_age_accepts_index_date_as_project_activity(tmp_path, modified, severities):
    _aged_memory(tmp_path, "user", 200, [])
    _write(tmp_path / "projects" / "-proj" / "sessions-index.json",
           json.dumps({"entries": [{"projectPath": str(tmp_path), "modified": modified}]}))
    assert [f.severity for f in check_memory(tmp_path, NOW)] == severities


# --- integration ---


def test_run_reports_and_is_ordered(tmp_path):
    (tmp_path / "plugins" / "cache" / "official" / "ghost" / "1.0.0").mkdir(parents=True)
    _write(tmp_path / "plugins" / "installed_plugins.json", json.dumps({"plugins": {}}))
    result = audit_filesystem.run(tmp_path, NOW)
    assert result["audit"] == "filesystem"
    assert result["scanned"]["as_of"] == "2026-05-31"
    assert result["summary"]["LOW"] >= 1


def test_human_size_reads_cleanly():
    assert human_size(0) == "0B"
    assert human_size(2048) == "2.0KB"
