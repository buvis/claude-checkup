"""Tests for path resolution: config dir, the lossy project-dir decoder, telemetry."""

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import claude_paths
import pytest
from claude_paths import (
    STALENESS_DAYS,
    _parse_iso,
    any_usage_telemetry,
    config_dir,
    decode_project_dir,
    iter_jsonl,
    iter_jsonl_numbered,
    last_session_date,
    parse_iso,
    resolve_project_path,
    telemetry_sources,
)


def test_config_dir_respects_env(monkeypatch, tmp_path):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    assert config_dir() == tmp_path


def test_config_dir_defaults_to_home_dotclaude(monkeypatch):
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    assert config_dir() == Path.home() / ".claude"


def test_decode_simple_path():
    assert decode_project_dir("-Users-you-git") == "/Users/you/git"


def test_decode_keeps_double_slash_for_dot_segments():
    # `/.` encodes to `--`, decoding naively yields `//` which the resolver corrects.
    assert decode_project_dir("-Users-you--claude") == "/Users/you//claude"


def test_resolve_prefers_sessions_index(tmp_path):
    pdir = tmp_path / "-whatever"
    pdir.mkdir()
    (pdir / "sessions-index.json").write_text(
        json.dumps({"entries": [{"projectPath": "/real/path", "modified": "2026-05-01T00:00:00Z"}]})
    )
    got = resolve_project_path(pdir, exists=lambda _p: False)
    assert got.status == "RESOLVED"
    assert got.path == "/real/path"


def test_resolve_decodes_and_verifies(tmp_path):
    pdir = tmp_path / "-x-y"
    pdir.mkdir()
    got = resolve_project_path(pdir, exists=lambda p: p == "/x/y")
    assert got.status == "RESOLVED"
    assert got.path == "/x/y"


def test_resolve_applies_dot_prefix_correction(tmp_path):
    pdir = tmp_path / "-x--y"
    pdir.mkdir()
    got = resolve_project_path(pdir, exists=lambda p: p == "/x/.y")
    assert got.status == "RESOLVED"
    assert got.path == "/x/.y"


def test_resolve_never_returns_a_guessed_path(tmp_path):
    # The deletion-safety invariant: if nothing verifies, return UNRESOLVED, not a guess.
    pdir = tmp_path / "-x--y"
    pdir.mkdir()
    got = resolve_project_path(pdir, exists=lambda _p: False)
    assert got.status == "UNRESOLVED"
    assert got.path is None


def test_last_session_date_from_index(tmp_path):
    pdir = tmp_path / "-p"
    pdir.mkdir()
    (pdir / "sessions-index.json").write_text(
        json.dumps(
            {
                "entries": [
                    {"modified": "2026-03-01T10:00:00Z"},
                    {"modified": "2026-05-20T10:00:00Z"},
                ]
            }
        )
    )
    got = last_session_date(pdir)
    assert got == datetime(2026, 5, 20, 10, 0, tzinfo=timezone.utc)


def test_iter_jsonl_skips_malformed_lines(tmp_path):
    f = tmp_path / "s.jsonl"
    f.write_text('{"a": 1}\nnot json\n{"b": 2}\n')
    rows = list(iter_jsonl(f))
    assert rows == [{"a": 1}, {"b": 2}]


def test_telemetry_presence_detects_sources(tmp_path):
    assert any_usage_telemetry(tmp_path) is False
    (tmp_path / "instincts").mkdir()
    (tmp_path / "instincts" / "projects.json").write_text("{}")
    sources = telemetry_sources(tmp_path)
    assert sources["instincts"] is True
    assert sources["warden_audit"] is False
    assert any_usage_telemetry(tmp_path) is True


def test_decode_non_anchored_name():
    # A name without a leading dash is decoded relative (rare, but must not crash).
    assert decode_project_dir("x-y") == "x/y"


def test_resolve_falls_back_to_jsonl_cwd(tmp_path):
    pdir = tmp_path / "-unresolvable"
    pdir.mkdir()
    (pdir / "a.jsonl").write_text(json.dumps({"cwd": "/from/jsonl"}) + "\n")
    got = resolve_project_path(pdir, exists=lambda _p: False)
    assert got.status == "RESOLVED"
    assert got.path == "/from/jsonl"


def test_malformed_index_is_ignored(tmp_path):
    pdir = tmp_path / "-x-y"
    pdir.mkdir()
    (pdir / "sessions-index.json").write_text("{ not json")
    # Falls through to a verified decode rather than crashing on bad JSON.
    got = resolve_project_path(pdir, exists=lambda p: p == "/x/y")
    assert got.status == "RESOLVED"
    assert got.path == "/x/y"


def test_last_session_date_falls_back_to_jsonl_mtime(tmp_path):
    pdir = tmp_path / "-p"
    pdir.mkdir()
    (pdir / "s.jsonl").write_text("{}\n")
    got = last_session_date(pdir)
    assert got is not None
    assert got.tzinfo is timezone.utc


def test_last_session_date_unknown_when_empty(tmp_path):
    pdir = tmp_path / "-empty"
    pdir.mkdir()
    assert last_session_date(pdir) is None


def _index(pdir, *stamps):
    pdir.mkdir(exist_ok=True)
    (pdir / "sessions-index.json").write_text(json.dumps({"entries": [{"modified": s} for s in stamps]}))


def _transcript(pdir, name, when):
    path = pdir / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}\n")
    os.utime(path, (when.timestamp(), when.timestamp()))


def _utc(month, day):
    return datetime(2026, month, day, 12, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("newest_name", ["a.jsonl", "m.jsonl", "z.jsonl"])
def test_last_session_date_newest_transcript_beats_a_stale_index(tmp_path, newest_name):
    pdir = tmp_path / "-p"
    _index(pdir, "2026-01-05T00:00:00Z", "2026-02-05T00:00:00Z")
    for day, name in enumerate(["a.jsonl", "m.jsonl", "z.jsonl"], start=1):
        _transcript(pdir, name, _utc(5, 20) if name == newest_name else _utc(3, day))
    got = last_session_date(pdir)
    assert got == _utc(5, 20)
    assert got.utcoffset() == timedelta(0)


def test_last_session_date_newer_index_stamp_beats_older_transcripts(tmp_path):
    pdir = tmp_path / "-p"
    _index(pdir, "2026-02-01T00:00:00Z", "2026-05-25T12:00:00Z", "garbage", "2026-01-01T00:00:00Z")
    _transcript(pdir, "a.jsonl", _utc(3, 1))
    _transcript(pdir, "b.jsonl", _utc(4, 1))
    assert last_session_date(pdir) == _utc(5, 25)


def test_last_session_date_reads_each_project_dir_it_is_given(tmp_path):
    for name, month in (("-one", 3), ("-two", 4)):
        (tmp_path / name).mkdir()
        _transcript(tmp_path / name, "s.jsonl", _utc(month, 7))
    assert last_session_date(tmp_path / "-one") == _utc(3, 7)
    assert last_session_date(tmp_path / "-two") == _utc(4, 7)


def test_last_session_date_counts_only_top_level_jsonl_files(tmp_path):
    pdir = tmp_path / "-p"
    pdir.mkdir()
    _transcript(pdir, "s.jsonl", _utc(2, 2))
    for near_miss in ("s.jsonl.bak", "s.json", "sjsonl", "sub/deep.jsonl"):
        _transcript(pdir, near_miss, _utc(5, 20))
    assert last_session_date(pdir) == _utc(2, 2)


@pytest.mark.parametrize(
    ("stamp", "expected"),
    [("2026-05-20T12:00:00", _utc(5, 20)), ("2026-04-11T12:00:00", _utc(4, 11))],
)
def test_last_session_date_reads_a_naive_index_stamp_as_utc(tmp_path, stamp, expected):
    pdir = tmp_path / "-p"
    _index(pdir, stamp)
    got = last_session_date(pdir)
    assert got == expected
    assert got.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    ("stamp", "transcript", "expected"),
    [
        ("2026-05-20T12:00:00", _utc(3, 1), _utc(5, 20)),
        ("2026-03-01T12:00:00", _utc(5, 20), _utc(5, 20)),
    ],
)
def test_last_session_date_compares_a_naive_stamp_with_a_transcript(tmp_path, stamp, transcript, expected):
    pdir = tmp_path / "-p"
    _index(pdir, stamp)
    _transcript(pdir, "s.jsonl", transcript)
    assert last_session_date(pdir) == expected


@pytest.mark.parametrize("broken_name", ["a-broken.jsonl", "z-broken.jsonl"])
def test_last_session_date_skips_a_broken_transcript_symlink(tmp_path, broken_name):
    pdir = tmp_path / "-p"
    pdir.mkdir()
    (pdir / broken_name).symlink_to(tmp_path / "gone")
    _transcript(pdir, "m.jsonl", _utc(4, 4))
    assert last_session_date(pdir) == _utc(4, 4)


def test_last_session_date_unknown_when_only_a_broken_symlink(tmp_path):
    pdir = tmp_path / "-p"
    pdir.mkdir()
    (pdir / "broken.jsonl").symlink_to(tmp_path / "gone")
    assert last_session_date(pdir) is None


def test_staleness_windows_documented():
    assert STALENESS_DAYS["permission"] == 30
    assert STALENESS_DAYS["project_orphan"] == 90
    assert STALENESS_DAYS["memory_project"] == 30
    assert STALENESS_DAYS["memory_user"] == 180


@pytest.mark.parametrize(
    ("value", "expected", "offset"),
    [
        ("2026-05-20T10:00:00Z", datetime(2026, 5, 20, 10, 0, tzinfo=timezone.utc), timedelta(0)),
        (
            "2025-01-02T03:04:05.250000Z",
            datetime(2025, 1, 2, 3, 4, 5, 250000, tzinfo=timezone.utc),
            timedelta(0),
        ),
        (
            "2026-05-20T10:00:00+02:00",
            datetime(2026, 5, 20, 8, 0, tzinfo=timezone.utc),
            timedelta(hours=2),
        ),
        (
            "2026-05-20T10:00:00-05:30",
            datetime(2026, 5, 20, 15, 30, tzinfo=timezone.utc),
            timedelta(hours=-5, minutes=-30),
        ),
    ],
)
def test_parse_iso_accepts_z_suffix_and_offsets(value, expected, offset):
    got = parse_iso(value)
    assert got == expected
    assert got.utcoffset() == offset


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "garbage",
        "Z",
        "2026-13-20T10:00:00Z",
        "2026-05-20T10:00:00Zjunk",
        "at 2026-05-20T10:00:00Z",
    ],
)
def test_parse_iso_returns_none_for_missing_or_unparseable_input(value):
    assert parse_iso(value) is None


def test_private_parse_iso_name_stays_an_alias_for_existing_callers():
    assert _parse_iso is parse_iso


def test_numbered_rows_report_physical_lines_across_blank_and_malformed_lines(tmp_path):
    f = tmp_path / "s.jsonl"
    f.write_text(
        "not json\n"  # 1
        '{"a": 1}\n'  # 2
        "\n"  # 3
        "   \n"  # 4
        '{"broken": \n'  # 5
        '{"a": 9} trailing\n'  # 6
        '{"b": 2}\n'  # 7
        "\n"  # 8
        '{"c": 3}',  # 9, no final newline
        encoding="utf-8",
    )
    assert list(iter_jsonl_numbered(f)) == [(2, {"a": 1}), (7, {"b": 2}), (9, {"c": 3})]


def test_only_json_objects_are_yielded_and_skipped_values_still_count(tmp_path):
    f = tmp_path / "s.jsonl"
    f.write_text(
        '[{"a": 1}]\n"{\\"a\\": 1}"\n42\nnull\ntrue\n{"kept": [1, 2]}\n[]\n{}\n',
        encoding="utf-8",
    )
    assert list(iter_jsonl_numbered(f)) == [(6, {"kept": [1, 2]}), (8, {})]
    assert list(iter_jsonl(f)) == [{"kept": [1, 2]}, {}]


def test_unicode_line_separator_inside_a_value_does_not_split_the_line(tmp_path):
    f = tmp_path / "s.jsonl"
    f.write_text('{"a": "x\u2028y"}\n{"b": 2}\n', encoding="utf-8")
    assert list(iter_jsonl_numbered(f)) == [(1, {"a": "x\u2028y"}), (2, {"b": 2})]


def test_empty_file_yields_no_rows(tmp_path):
    f = tmp_path / "empty.jsonl"
    f.write_text("", encoding="utf-8")
    assert list(iter_jsonl_numbered(f)) == []
    assert list(iter_jsonl(f)) == []


def test_relative_path_is_read_from_the_current_directory(monkeypatch, tmp_path):
    for name, value in (("first", "one"), ("second", "two")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "s.jsonl").write_text(json.dumps({"v": value}) + "\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path / "first")
    assert list(iter_jsonl_numbered(Path("s.jsonl"))) == [(1, {"v": "one"})]
    monkeypatch.chdir(tmp_path / "second")
    assert list(iter_jsonl_numbered(Path("s.jsonl"))) == [(1, {"v": "two"})]


@pytest.mark.parametrize("name", ["missing.jsonl", "."])
def test_unreadable_path_raises_from_numbered_and_is_silent_from_iter_jsonl(tmp_path, name):
    # "." resolves to tmp_path itself: a directory cannot be opened as a file.
    path = tmp_path / name
    with pytest.raises(OSError):
        list(iter_jsonl_numbered(path))
    assert list(iter_jsonl(path)) == []


@pytest.mark.parametrize("reader", [iter_jsonl_numbered, iter_jsonl])
def test_invalid_utf8_raises_unicode_decode_error(tmp_path, reader):
    f = tmp_path / "s.jsonl"
    f.write_bytes(b'{"a": 1}\n{"b": "\xff\xfe"}\n')
    with pytest.raises(UnicodeDecodeError):
        list(reader(f))


def test_numbered_rows_are_decoded_as_utf8_under_a_non_utf8_locale(tmp_path):
    f = tmp_path / "s.jsonl"
    f.write_bytes('{"name": "Tomáš"}\n'.encode("utf-8"))
    script = (
        "import locale, sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]);"
        "from claude_paths import iter_jsonl_numbered;"
        "assert locale.getpreferredencoding(False).upper() != 'UTF-8';"
        "print(ascii(list(iter_jsonl_numbered(Path(sys.argv[2])))))"
    )
    lib = str(Path(claude_paths.__file__).parent)
    env = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
    got = subprocess.run(
        [sys.executable, "-c", script, lib, str(f)],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert got.returncode == 0, got.stderr
    assert got.stdout.strip() == ascii([(1, {"name": "Tomáš"})])


needs_permissions = pytest.mark.skipif(
    not hasattr(os, "geteuid") or os.geteuid() == 0, reason="needs file permissions"
)


def _touch(root, *relpaths):
    for rel in relpaths:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}\n")


def _walk(root, *wanted):
    """Run the walker; return the found paths relative to root and the errors."""
    errors = []
    found = claude_paths.walk_transcripts(root, errors.append, *wanted)
    return [p.relative_to(root).as_posix() for p in found], errors


def test_walk_returns_every_jsonl_below_every_project_sorted(tmp_path):
    _touch(tmp_path, "-b/z.jsonl", "-b/a.jsonl", "-a/s1/subagents/deep/agent.jsonl", "-a/s2.jsonl")
    _touch(tmp_path, "-a/s.jsonl.bak", "-a/s.json", "-a/sjsonl", "root-level.jsonl")
    (tmp_path / "-empty").mkdir()

    found, errors = _walk(tmp_path)

    assert found == ["-a/s1/subagents/deep/agent.jsonl", "-a/s2.jsonl", "-b/a.jsonl", "-b/z.jsonl"]
    assert errors == []


def test_walk_of_an_empty_root_returns_nothing(tmp_path):
    assert _walk(tmp_path) == ([], [])


@pytest.mark.parametrize(
    ("wanted", "expected"),
    [
        ("buvis-foo", ["-src-buvis-foo-docs/s.jsonl", "-src-buvis-foo/s.jsonl"]),
        ("bar", ["-src-buvis-bar/s.jsonl", "-src-buvis-bar/buvis-foo/buvis-foo.jsonl"]),
        ("absent", []),
    ],
)
def test_walk_keeps_only_projects_whose_directory_name_contains_wanted(tmp_path, wanted, expected):
    _touch(tmp_path, "-src-buvis-foo/s.jsonl", "-src-buvis-foo-docs/s.jsonl", "-src-buvis_foo/s.jsonl")
    _touch(tmp_path, "-src-buvis-bar/s.jsonl", "-src-buvis-bar/buvis-foo/buvis-foo.jsonl")

    found, errors = _walk(tmp_path, wanted)

    assert sorted(found) == sorted(expected)
    assert errors == []


def test_walk_with_empty_wanted_keeps_all_projects(tmp_path):
    _touch(tmp_path, "-one/s.jsonl", "-two/s.jsonl")

    assert _walk(tmp_path, "") == (["-one/s.jsonl", "-two/s.jsonl"], [])


def test_walk_follows_a_symlinked_project_directory(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    _touch(tmp_path, "elsewhere/s.jsonl", "elsewhere/sub/t.jsonl")
    (root / "-linked").symlink_to(tmp_path / "elsewhere", target_is_directory=True)

    assert _walk(root) == (["-linked/s.jsonl", "-linked/sub/t.jsonl"], [])


def test_walk_does_not_report_stray_files_or_dangling_links(tmp_path):
    root = tmp_path / "root"
    _touch(root, "-p/s.jsonl", "stray.txt")
    (root / "-dangling").symlink_to(tmp_path / "gone")
    (root / "-through-a-file").symlink_to(root / "stray.txt" / "below")

    assert _walk(root) == (["-p/s.jsonl"], [])


@needs_permissions
@pytest.mark.parametrize("sealed", ["-sealed", "-open/sealed"])
def test_walk_reports_an_unreadable_directory_and_keeps_the_rest(tmp_path, sealed):
    _touch(tmp_path, "-open/s.jsonl", f"{sealed}/in.jsonl")
    (tmp_path / sealed).chmod(0)
    try:
        found, errors = _walk(tmp_path)
    finally:
        (tmp_path / sealed).chmod(0o700)

    assert found == ["-open/s.jsonl"]
    (error,) = errors
    assert isinstance(error, PermissionError)
    assert Path(error.filename) == tmp_path / sealed


@needs_permissions
def test_walk_reports_a_symlinked_project_with_an_unreachable_target(tmp_path):
    root = tmp_path / "root"
    _touch(root, "-p/s.jsonl")
    _touch(tmp_path, "vault/target/s.jsonl")
    (root / "-linked").symlink_to(tmp_path / "vault" / "target", target_is_directory=True)
    (tmp_path / "vault").chmod(0)
    try:
        found, errors = _walk(root)
    finally:
        (tmp_path / "vault").chmod(0o700)

    assert found == ["-p/s.jsonl"]
    (error,) = errors
    assert isinstance(error, PermissionError)
    assert Path(error.filename) == root / "-linked"
