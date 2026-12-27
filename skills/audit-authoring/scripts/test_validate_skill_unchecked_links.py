"""Tests for links that validate_skill.py cannot check."""

from __future__ import annotations

import errno
import os
from pathlib import Path

import pytest

from test_validate_skill import make_skill, skill_text
from validate_skill import validate_skill


def fail_stat(monkeypatch: pytest.MonkeyPatch, name: str, failure: OSError) -> None:
    """Make stat of a file with the given name raise; stat all others for real."""
    # Python 3.10 and older bind pathlib's stat early, so patch Path.stat too.
    for owner in (os, Path):

        def stat(path, *args, real=owner.stat, **kwargs):
            if isinstance(path, (str, os.PathLike)) and Path(path).name == name:
                raise failure
            return real(path, *args, **kwargs)

        monkeypatch.setattr(owner, "stat", stat)


@pytest.mark.parametrize(
    ("code", "reason"),
    [
        pytest.param(errno.EIO, "Input/output error", id="io_error"),
        pytest.param(errno.EPERM, "Operation not permitted", id="not_permitted"),
    ],
)
def test_unchecked_link_warning_gives_the_system_error_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: int, reason: str
) -> None:
    skill = make_skill(tmp_path, skill_text(body="See [a](references/bad.md)."))
    (skill / "references").mkdir()
    (skill / "references" / "bad.md").write_text("x")
    fail_stat(monkeypatch, "bad.md", OSError(code, reason))

    assert validate_skill(skill) == (
        [],
        [f"Reference could not be checked: [references/bad.md] - {reason}"],
    )


def test_every_unchecked_link_is_reported_and_later_links_are_still_checked(
    tmp_path: Path,
) -> None:
    links = "[a](references/locked/a.md) [b](references/missing.md) [c](assets/locked/a.md)"
    skill = make_skill(tmp_path, skill_text(body=links))
    locked_dirs = [skill / dirname / "locked" for dirname in ("references", "assets")]
    for locked in locked_dirs:
        locked.mkdir(parents=True)
        (locked / "a.md").write_text("x")
        locked.chmod(0)
    try:
        if os.access(locked_dirs[0], os.R_OK):
            pytest.skip("this user can read a mode-000 directory")

        assert validate_skill(skill) == (
            ["Broken reference: [references/missing.md] - file not found"],
            [
                "Reference could not be checked: [references/locked/a.md] - Permission denied",
                "Reference could not be checked: [assets/locked/a.md] - Permission denied",
            ],
        )
    finally:
        for locked in locked_dirs:
            locked.chmod(0o700)
