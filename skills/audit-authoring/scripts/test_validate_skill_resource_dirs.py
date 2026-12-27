"""Tests for the scripts/, references/ and assets/ checks of validate_skill.py."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from test_validate_skill import DENIED, SCRIPT, fail_listing, make_skill, skill_text
from validate_skill import validate_skill

RESOURCE_DIRS = ("scripts", "references", "assets")
BROKEN = OSError(5, "Input/output error")
STALE = OSError(116, "Stale file handle")


def test_resource_dirs_with_content_are_not_warned(tmp_path: Path) -> None:
    skill = make_skill(tmp_path, skill_text())
    for dirname in RESOURCE_DIRS:
        (skill / dirname).mkdir()
        (skill / dirname / "file.txt").write_text("x")

    assert validate_skill(skill) == ([], [])


def test_regular_files_named_like_resource_dirs_are_not_warned(tmp_path: Path) -> None:
    skill = make_skill(tmp_path, skill_text())
    for dirname in RESOURCE_DIRS:
        (skill / dirname).write_text("x")

    assert validate_skill(skill) == ([], [])


@pytest.mark.parametrize(
    "failures",
    [
        *({dirname: DENIED} for dirname in RESOURCE_DIRS),
        *({dirname: BROKEN} for dirname in RESOURCE_DIRS),
        *({dirname: STALE} for dirname in RESOURCE_DIRS),
        {"scripts": DENIED, "references": STALE},
        {"scripts": BROKEN, "assets": DENIED},
        {"references": STALE, "assets": BROKEN},
        {"scripts": STALE, "references": DENIED, "assets": BROKEN},
    ],
    ids=lambda failures: "-".join(f"{d}_{e.errno}" for d, e in failures.items()),
)
def test_each_unreadable_dir_is_warned_and_the_others_are_still_checked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failures: dict[str, OSError]
) -> None:
    skill = make_skill(tmp_path, skill_text())
    for dirname in RESOURCE_DIRS:
        (skill / dirname).mkdir()
    fail_listing(monkeypatch, failures)

    errors, warnings = validate_skill(skill)

    expected = [
        f"{dirname}/ could not be read: {failures[dirname].strerror}"
        if dirname in failures
        else f"{dirname}/ is empty - add content or remove it"
        for dirname in RESOURCE_DIRS
    ]
    # The contract does not fix the order of the warnings.
    assert (errors, sorted(warnings)) == ([], sorted(expected))


UNREADABLE_DIR_PROBE = """
import os
import runpy
import sys

def deny(path=".", *args):
    raise PermissionError(13, "Permission denied", str(path))

sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
os.listdir = os.scandir = deny
runpy.run_path(sys.argv[0], run_name="__main__")
"""


@pytest.mark.parametrize(
    ("extra", "code", "report"),
    [
        pytest.param("", 0, "\n[OK] Valid with 1 warning(s)\n", id="valid"),
        pytest.param(
            "context: thread",
            1,
            "[ERROR] context must be 'fork', got 'thread'\n"
            "\n[FAIL] 1 error(s), 1 warning(s)\n",
            id="errors",
        ),
    ],
)
def test_unreadable_dir_does_not_change_the_exit_code(
    tmp_path: Path, extra: str, code: int, report: str
) -> None:
    skill = make_skill(tmp_path, skill_text(extra))
    (skill / "assets").mkdir()

    result = subprocess.run(
        [sys.executable, "-c", UNREADABLE_DIR_PROBE, str(SCRIPT), str(skill)],
        capture_output=True,
        text=True,
        timeout=30,
    )

    warning = "[WARN] assets/ could not be read: Permission denied\n"
    assert (result.returncode, result.stdout) == (
        code,
        f"Validating skill: demo\n\n{warning}{report}",
    ), result.stderr
