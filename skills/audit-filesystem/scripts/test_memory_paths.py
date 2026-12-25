"""Tests for check_memory: memories that cite a path that does not exist."""

import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest
from checks_memory import check_memory
from findings import Finding

NOW = datetime(2026, 5, 31, tzinfo=timezone.utc)
FIX = "verify - the memory may document the removal itself"
BODY_LINE = 6  # first line after the frontmatter that _memory writes


def _write(path, text=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _set_age_days(path, days):
    ts = NOW.timestamp() - days * 86400
    os.utime(path, (ts, ts))


@pytest.fixture
def config(tmp_path, monkeypatch):
    """Audited config dir, with HOME in a sibling dir. Both hold a few real paths."""
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    _write(home / "real.md")
    _write(home / "My Notes" / "plan.md")
    _write(home / "Library" / "Application Support" / "x.json")
    _write(home / "Mystery")
    (home / "dangling.md").symlink_to(home / "no-target.md")
    _write(tmp_path / "cfg" / "real.md")
    return tmp_path / "cfg"


def _memory(config, body, name="note.md", project="-proj", mtype="reference", age=1):
    path = config / "projects" / project / "memory" / name
    _write(path, f"---\nname: n\nmetadata:\n  type: {mtype}\n---\n{body}")
    _set_age_days(path, age)
    return path


def _contradictions(config):
    found = [f for f in check_memory(config, NOW) if "memory cites missing path" in f.title]
    return sorted(found, key=lambda f: (f.file, f.line, f.title))


def _finding(path, token, cited, line=BODY_LINE):
    project = path.parent.parent.name
    title = f"{project}/{path.name}: memory cites missing path {token}, {cited}"
    return Finding("LOW", title, FIX, file=str(path), line=line, audit="filesystem")


# --- what is reported ---


@pytest.mark.parametrize("age", [1, 400])
@pytest.mark.parametrize("transcript_ages", [[], [200], [1]])
@pytest.mark.parametrize("mtype", ["project", "user", "feedback", "reference", "bogus"])
def test_missing_paths_are_low_whatever_the_type_age_or_project_activity(config, mtype, transcript_ages, age):
    absolute = f"{config}/gone/b.md"
    long_line = f"Then {absolute} " + "and more words " * 60 + "end"
    path = _memory(config, f"Intro\n  Run ~/gone/a.md first  \n\n{long_line}\n", mtype=mtype, age=age)
    for i, age in enumerate(transcript_ages):
        _write(path.parent.parent / f"s{i}.jsonl", "{}\n")
        _set_age_days(path.parent.parent / f"s{i}.jsonl", age)

    assert _contradictions(config) == [
        _finding(path, "~/gone/a.md", "cited as: Run ~/gone/a.md first", line=7),
        _finding(path, absolute, f"cited as: {long_line}", line=9),
    ]


@pytest.mark.parametrize(
    ("header", "line"),
    [
        ("", 1),
        ("---\nname: n\ndescription: d\nmetadata:\n  node_type: memory\n  type: user\n---\n\n", 9),
    ],
)
def test_line_number_counts_from_the_top_of_the_file_whatever_the_frontmatter(config, header, line):
    path = config / "projects" / "-proj" / "memory" / "note.md"
    _write(path, f"{header}see ~/gone/a.md\n")
    _set_age_days(path, 1)
    assert _contradictions(config) == [
        _finding(path, "~/gone/a.md", "cited as: see ~/gone/a.md", line=line)]


def test_further_missing_paths_on_a_line_point_to_the_first_missing_one(config):
    line = "Moved ~/real.md, ~/gone/z.md, ~/gone/b.md and ~/gone/c.md"
    path = _memory(config, line)
    assert _contradictions(config) == [
        _finding(path, "~/gone/b.md", "cited on the same line as ~/gone/z.md"),
        _finding(path, "~/gone/c.md", "cited on the same line as ~/gone/z.md"),
        _finding(path, "~/gone/z.md", f"cited as: {line}"),
    ]


def test_repeated_path_is_reported_once_at_its_first_line(config):
    path = _memory(config, "~/gone/a.md and ~/gone/a.md:12\nagain ~/gone/a.md with ~/gone/a.md.bak")
    assert _contradictions(config) == [
        _finding(path, "~/gone/a.md", "cited as: ~/gone/a.md and ~/gone/a.md:12"),
        _finding(path, "~/gone/a.md.bak", "cited as: again ~/gone/a.md with ~/gone/a.md.bak", line=7),
    ]


def test_every_missing_path_is_reported_without_a_cap(config):
    path = _memory(config, "\n".join(f"see ~/gone/{i}.md" for i in range(60)))
    assert _contradictions(config) == [
        _finding(path, f"~/gone/{i}.md", f"cited as: see ~/gone/{i}.md", line=BODY_LINE + i)
        for i in range(60)
    ]


def test_each_memory_reports_its_own_citation_but_the_index_is_never_scanned(config):
    first = _memory(config, "see ~/gone/a.md", name="MEMORY-notes.md", project="-one")
    _memory(config, "", name="empty.md", project="-one")
    sibling = _memory(config, "see ~/gone/a.md", name="other.md", project="-one")
    _write(first.parent / "MEMORY.md", "- [N](MEMORY-notes.md) — x\n- [E](empty.md) — x\nsee ~/gone/index.md\n")
    second = _memory(config, "see ~/gone/a.md", project="-two")
    assert _contradictions(config) == [
        _finding(first, "~/gone/a.md", "cited as: see ~/gone/a.md"),
        _finding(sibling, "~/gone/a.md", "cited as: see ~/gone/a.md"),
        _finding(second, "~/gone/a.md", "cited as: see ~/gone/a.md"),
    ]


def test_home_paths_follow_the_home_variable(config, tmp_path, monkeypatch):
    path = _memory(config, "see ~/real.md")
    assert _contradictions(config) == []
    monkeypatch.setenv("HOME", str(tmp_path / "other-home"))
    assert _contradictions(config) == [_finding(path, "~/real.md", "cited as: see ~/real.md")]


def test_config_dir_behind_a_symlink_is_recognized_by_both_names(config, tmp_path):
    link = tmp_path / "link"
    link.symlink_to(config)
    _memory(config, f"{link}/gone/a.md\n{config}/gone/b.md")
    path = link / "projects" / "-proj" / "memory" / "note.md"
    assert _contradictions(link) == [
        _finding(path, f"{link}/gone/a.md", f"cited as: {link}/gone/a.md"),
        _finding(path, f"{config}/gone/b.md", f"cited as: {config}/gone/b.md", line=7),
    ]


# --- how a token is cut out of a line ---


@pytest.mark.parametrize(
    "line",
    [
        "~/gone/a.md",
        "run `~/gone/a.md` now",
        'run "~/gone/a.md" now',
        "run '~/gone/a.md' now",
        "the script (~/gone/a.md) is old",
        "the script [~/gone/a.md] is old",
        "path=~/gone/a.md",
        "~/gone/a.md; then stop",
        "~/gone/a.md|b",
        "~/gone/a.md:12",
        "~/gone/a.md:12-20",
        "~/gone/a.md:12:5",
        "~/gone/a.md:12-20:5",
        "~/gone/a.md#anchor",
        "~/gone/a.md#intro...",
        "see ~/gone/a.md.",
        "see ~/gone/a.md:",
        "see ~/gone/a.md!",
        "see ~/gone/a.md:12.",
        "see ~/gone/a.md#anchor.",
        "see https://example.com/docs and ~/gone/a.md",
        "~/gone/a.md,https://example.com/docs",
    ],
)
def test_delimiters_and_suffixes_are_not_part_of_the_path(config, line):
    path = _memory(config, line)
    assert _contradictions(config) == [_finding(path, "~/gone/a.md", f"cited as: {line}")]


@pytest.mark.parametrize(
    "token",
    [
        "/usr/gone-xyz",  # two components under a real root dir
        "/var/gone-xyz/a.log",  # shares /var with the temp prefix /var/folders
        "/etc/gone-xyz.conf",
        "~/no-parent/deeper/a.md",
        "~/gone/repo/",  # a missing dir, the slash stays in the token
        "~/real.md/child",  # the parent is a file
        "~/dangling.md",
        "~/Myst",  # prefix of "Mystery", which has no space after it
    ],
)
def test_near_misses_of_the_skip_rules_are_reported(config, token):
    path = _memory(config, f"see {token}")
    assert _contradictions(config) == [_finding(path, token, f"cited as: see {token}")]


# --- what is not reported ---


@pytest.mark.parametrize(
    "line",
    [
        "~/real.md and CONFIG/real.md and CONFIG/projects",
        "~/real.md:12 and ~/real.md#anchor and ~/real.md.",
        "https://example.com/usr/gone-xyz/a",
        "https://example.com/?next=/usr/gone-xyz/a",
        "run /login or /gone-xyz",
        "GET /api-gone-xyz/v1/users",
        "~/gone/*.md",
        "~/gone/a?.md",
        "~/gone/<name>/a.md",
        "~/gone/{name}/a.md",
        "~/gone/$NAME/a.md",
        "~/gone/[id]/a.md",
        "~/gone/.../a.md",
        "~/gone/…/a.md",
        "~/gone-nope-...",
        "see `~/gone/nope-...`.",
        "~/My Notes/plan.md",
        "~/Library/Application Support/x.json",
        "~/Some\\ Dir/a.md",
        "~/gone/a\0b.md",
        "/usr/gone-x:/usr/gone-y",
        "~/gone-x:~/gone-y",
        "/tmp/gone-xyz/a.log",
        "/private/tmp/gone-xyz/a.log",
        "/var/folders/gone-xyz/a.log",
        "/private/var/folders/gone-xyz/a.log",
        "src/usr/gone.md ./gone/a.md ../gone/a.md",
        "~/" + "n" * 300,  # the name is too long to stat, so nothing is proven
    ],
)
def test_lines_without_a_provably_missing_path_are_skipped(config, line):
    # the second line is a control: the scan ran and went on past the skipped one
    path = _memory(config, line.replace("CONFIG", str(config)) + "\nsee ~/gone/control.md")
    assert _contradictions(config) == [
        _finding(path, "~/gone/control.md", "cited as: see ~/gone/control.md", line=7)]


@pytest.mark.parametrize(
    "line",
    [
        "* **Note**: ~/gone/*.md moved to ~/gone/a.md",
        "- ran /login, then ~/gone/a.md",
        "/tmp/gone-xyz/a.log came from ~/gone/a.md",
        "~/My Notes/plan.md replaced ~/gone/a.md",
    ],
)
def test_skipped_token_does_not_mute_the_rest_of_its_line(config, line):
    path = _memory(config, line)
    assert _contradictions(config) == [_finding(path, "~/gone/a.md", f"cited as: {line}")]


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read a dir with mode 000")
def test_path_in_an_unreadable_dir_is_not_called_missing(config, tmp_path):
    locked = tmp_path / "home" / "locked"
    _write(locked / "real.md")
    path = _memory(config, "see ~/locked/real.md\nsee ~/gone/control.md")
    locked.chmod(0o000)
    try:
        found = _contradictions(config)
    finally:
        locked.chmod(0o755)
    assert found == [_finding(path, "~/gone/control.md", "cited as: see ~/gone/control.md", line=7)]


def test_temp_path_that_only_shares_the_config_name_prefix_is_skipped():
    # an explicit /tmp dir, so that the result does not depend on TMPDIR
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        audited = Path(tmp) / "cfg"
        path = _memory(audited, f"{audited}-old/gone.md\n{audited}/gone.md")
        assert _contradictions(audited) == [
            _finding(path, f"{audited}/gone.md", f"cited as: {audited}/gone.md", line=7)]
