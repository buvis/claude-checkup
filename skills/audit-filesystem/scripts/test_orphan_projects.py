"""Tests for the orphan project config fix of check_projects."""

import json
import shlex
from datetime import datetime, timedelta, timezone
from pathlib import Path
from shlex import quote

import pytest
from checks_projects import check_projects
from disk import human_size

NOW = datetime(2026, 5, 31, tzinfo=timezone.utc)
GONE = "/definitely/not/here/xyz"


def _write(path: Path, text: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _project(config: Path, name: str, source: str = GONE, padding: int = 0) -> Path:
    pdir = config / "projects" / name
    _write(pdir / "sessions-index.json", json.dumps({"entries": [{"projectPath": source}]}))
    if padding:
        _write(pdir / "notes.txt", "x" * padding)
    return pdir


def _note(pdir: Path) -> str:
    size = sum(p.stat().st_size for p in pdir.rglob("*") if p.is_file())
    return f"  # reclaims {human_size(size)}"


def _archive_fix(pdir: Path, archive: Path) -> str:
    return f"mv {quote(str(pdir))} {quote(str(archive) + '/')}{_note(pdir)}"


def _trash_fix(config: Path, pdir: Path, date: str = "2026-05-31") -> str:
    trash = config / "_checkup_trash" / date / "projects"
    move = f"mv {quote(str(pdir))} {quote(str(trash) + '/')}"
    return f"mkdir -p {quote(str(trash))} && {move}{_note(pdir)}"


def _orphans(config: Path, now: datetime = NOW) -> list:
    return [f for f in check_projects(config, now) if "orphan project config" in f.title]


def _snapshot(root: Path) -> list:
    return sorted((str(p), p.read_bytes() if p.is_file() else None) for p in root.rglob("*"))


def _symlinked_config(root: Path) -> Path:
    config = root / "cfg"
    (root / "real" / "projects").mkdir(parents=True)
    config.mkdir()
    (config / "projects").symlink_to(root / "real" / "projects", target_is_directory=True)
    return config


@pytest.mark.parametrize("has_archive", [True, False])
@pytest.mark.parametrize(
    ("source", "padding"),
    [(GONE, 2048), ("/definitely/not/here/abc", 5000)],
)
def test_orphan_fix_moves_the_dir_and_keeps_the_rest_of_the_finding(
    tmp_path: Path, has_archive: bool, source: str, padding: int
) -> None:
    config = tmp_path / "cfg"
    pdir = _project(config, "-gone", source, padding)
    if has_archive:
        (config / "projects-archive").mkdir()
        expected = _archive_fix(pdir, config.resolve() / "projects-archive")
    else:
        expected = _trash_fix(config, pdir)

    [finding] = _orphans(config)

    assert finding.fix == expected
    assert "rm -rf" not in finding.fix
    assert finding.severity == "LOW"
    assert finding.title == f"orphan project config: {source} no longer exists"
    assert finding.file == str(pdir)


@pytest.mark.parametrize(
    ("now", "utc_date"),
    [
        (datetime(2027, 1, 1, 3, tzinfo=timezone(timedelta(hours=5))), "2026-12-31"),
        (datetime(2026, 5, 30, 22, tzinfo=timezone(timedelta(hours=-5))), "2026-05-31"),
    ],
)
def test_trash_path_uses_the_utc_date_of_now(tmp_path: Path, now: datetime, utc_date: str) -> None:
    pdir = _project(tmp_path, "-gone")

    fixes = [f.fix for f in _orphans(tmp_path, now)]

    assert fixes == [_trash_fix(tmp_path, pdir, utc_date)]


@pytest.mark.parametrize(
    "decoy",
    ["projects-archive", "projects-archived/keep", "old-projects-archive/keep"],
)
def test_only_a_directory_named_projects_archive_counts(tmp_path: Path, decoy: str) -> None:
    config = tmp_path / "cfg"
    pdir = _project(config, "-gone")
    _write(config / decoy)

    assert [f.fix for f in _orphans(config)] == [_trash_fix(config, pdir)]


@pytest.mark.parametrize("has_archive", [True, False])
def test_paths_with_spaces_are_quoted(tmp_path: Path, has_archive: bool) -> None:
    config = tmp_path / "my cfg"
    pdir = _project(config, "-gone project")
    if has_archive:
        (config / "projects-archive").mkdir()
        expected = ["mv", str(pdir), f"{config.resolve() / 'projects-archive'}/"]
    else:
        trash = config / "_checkup_trash" / "2026-05-31" / "projects"
        expected = ["mkdir", "-p", str(trash), "&&", "mv", str(pdir), f"{trash}/"]

    [finding] = _orphans(config)

    assert shlex.split(finding.fix, comments=True) == expected


@pytest.mark.parametrize(
    ("directories", "files", "chosen"),
    [
        (["real/projects-archive"], [], "real/projects-archive"),
        (["real/projects-archive", "cfg/projects-archive"], [], "real/projects-archive"),
        (["cfg/projects-archive"], [], "cfg/projects-archive"),
        (["cfg/projects-archive"], ["real/projects-archive"], "cfg/projects-archive"),
    ],
)
def test_symlinked_projects_dir_prefers_the_archive_beside_its_target(
    tmp_path: Path, directories: list, files: list, chosen: str
) -> None:
    root = tmp_path.resolve()
    config = _symlinked_config(root)
    pdir = _project(config, "-gone")
    for directory in directories:
        (root / directory).mkdir()
    for file in files:
        _write(root / file)

    [finding] = _orphans(config)
    command, source, dest = shlex.split(finding.fix, comments=True)

    assert (command, dest) == ("mv", f"{root / chosen}/")
    assert source in (str(pdir), str(pdir.resolve()))


def test_each_orphan_gets_its_own_move_and_other_projects_get_none(tmp_path: Path) -> None:
    config = tmp_path / "cfg"
    first = _project(config, "-gone", padding=2048)
    second = _project(config, "-other", "/definitely/not/here/abc", padding=5000)
    _project(config, "-gone-but-alive", str(tmp_path))
    (config / "projects" / "-zzz-nonexistent-xyz").mkdir()
    (config / "projects-archive").mkdir()
    archive = config.resolve() / "projects-archive"

    findings = check_projects(config, NOW)
    moves = sorted(f.fix for f in findings if f.fix and "mv " in f.fix)

    assert moves == sorted([_archive_fix(first, archive), _archive_fix(second, archive)])
    assert not any("rm -rf" in (f.fix or "") for f in findings)


@pytest.mark.parametrize("make_projects_dir", [True, False])
def test_no_projects_means_no_findings(tmp_path: Path, make_projects_dir: bool) -> None:
    if make_projects_dir:
        (tmp_path / "projects").mkdir()

    assert check_projects(tmp_path, NOW) == []


@pytest.mark.parametrize("has_archive", [True, False])
def test_check_moves_and_creates_nothing(tmp_path: Path, has_archive: bool) -> None:
    config = tmp_path / "cfg"
    _project(config, "-gone", padding=2048)
    if has_archive:
        (config / "projects-archive").mkdir()
    before = _snapshot(tmp_path)

    assert len(_orphans(config)) == 1
    assert _snapshot(tmp_path) == before
