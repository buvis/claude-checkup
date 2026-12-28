"""Tests for fix_findings: the path, frontmatter and journal-line helpers."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from fix_findings import (MAX_LINKS, SETTINGS_NAMES, definition_keys, is_present,
                          journal_line, names_trash_path, settings_lead_inside,
                          trail, trash_path)

TRASHED = "/c/_checkup_trash/2026-12-28/hooks/foo"
LOCATIONS = ("c/settings.json", "c/settings.local.json",
             "p/.claude/settings.json", "p/.claude/settings.local.json")

not_as_root = pytest.mark.skipif(os.geteuid() == 0, reason="root ignores permissions")


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    return folder


@pytest.fixture
def root(tmp_path):
    folder = tmp_path.resolve() / "root"
    _write(folder / "real/x/file")
    _write(folder / "out/c")
    return folder


@pytest.fixture
def locked(root):
    folder = root / "locked"
    _write(folder / "file")
    folder.chmod(0)
    yield folder
    folder.chmod(0o700)


@pytest.fixture
def tree(tmp_path):
    """A config dir `c` and a project `p`, with plain files at all settings paths."""
    folder = tmp_path.resolve() / "tree"
    for name in ("c/hooks/old.py", "c/skills/deep/SKILL.md", "c/checkup-undo-log.md",
                 "c/_checkup_trash/2026-12-28/hooks/gone.py", "p/.claude/hooks/own.py",
                 "dotfiles/settings.json", *LOCATIONS):
        _write(folder / name)
    return folder


def _write(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}\n")


def _link(path: Path, target: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or path.exists():
        path.unlink()
    path.symlink_to(str(target))


def _link_all(root: Path, links: dict) -> None:
    for name, target in links.items():
        _link(root / name, target.format(root=root))


def _steps(path: Path) -> list[str]:
    """The path and its parents from the top, without `/`."""
    return _below_top([str(step) for step in (*reversed(path.parents), path)])


def _below_top(steps: list[str]) -> list[str]:
    return [step for step in steps if step != "/"]


def _leads_inside(tree: Path) -> bool:
    return settings_lead_inside(tree / "c", tree / "p")


def test_limits_are_the_documented_ones():
    assert MAX_LINKS == 40
    assert SETTINGS_NAMES == ("settings.json", "settings.local.json")


# --- is_present -------------------------------------------------------------


@pytest.mark.parametrize("name", ["out/c", "real/x", "real", "to_file", "dangling", "loop"])
def test_file_folder_and_any_link_are_present(root, name):
    _link_all(root, {"to_file": "out/c", "dangling": "gone", "loop": "loop"})

    assert is_present(str(root / name)) is True


@pytest.mark.parametrize("name", [
    "gone", "gone/file", "out/c2", "real/x/fil", "real/x/file.py", "out/c/below",
    "dangling/file",
])
def test_missing_path_and_path_below_a_file_are_absent(root, name):
    _link_all(root, {"dangling": "gone"})

    assert is_present(str(root / name)) is False


@pytest.mark.parametrize("name", [
    pytest.param("loop/file", id="below a loop"),
    pytest.param("n" * 5_000, id="long name"),
])
def test_presence_that_cannot_be_decided_is_raised(root, name):
    _link_all(root, {"loop": "loop"})

    with pytest.raises(OSError):
        is_present(str(root / name))


@not_as_root
def test_presence_in_a_folder_without_search_permission_is_raised(locked):
    assert is_present(str(locked)) is True
    for name in ("file", "gone"):
        with pytest.raises(PermissionError):
            is_present(str(locked / name))


# --- trail ------------------------------------------------------------------


@pytest.mark.parametrize("name", [
    "out/c", "real/x/file", "real",
    "gone", "gone/a/b", "real/gone/b", "out/c/a/b",
])
def test_trail_without_links_is_each_step_also_below_a_file_or_a_missing_folder(root, name):
    assert _below_top(trail(str(root / name))) == _steps(root / name)


@pytest.mark.parametrize("links, name, expected", [
    pytest.param({"link": "real/x"}, "link/file",
                 ["link", "real", "real/x", "real/x/file"], id="relative"),
    pytest.param({"link": "{root}/real/x"}, "link/file",
                 ["link", "real", "real/x", "real/x/file"], id="absolute"),
    pytest.param({"s.json": "hooks/b", "hooks/b": "../out/c"}, "s.json",
                 ["s.json", "hooks", "hooks/b", "out", "out/c"],
                 id="chain through a folder"),
    pytest.param({"s.json": "{root}/hooks/b", "hooks/b": "{root}/out/c"}, "s.json",
                 ["s.json", "hooks", "hooks/b", "out", "out/c"],
                 id="absolute chain through a folder"),
    pytest.param({"alias": "deep/er/dir", "deep/er/dir/up": "../x"}, "alias/up",
                 ["alias", "deep", "deep/er", "deep/er/dir", "deep/er/dir/up", "deep/er/x"],
                 id="parent of the resolved folder"),
    pytest.param({"link": "gone/x"}, "link", ["link", "gone", "gone/x"], id="dangling"),
    pytest.param({"link": ".//real/./x/"}, "link", ["link", "real", "real/x"],
                 id="dots and empty segments"),
])
def test_trail_holds_each_link_and_each_step_of_its_target(root, links, name, expected):
    _link_all(root, links)
    path = str(root / name)

    steps = trail(path)

    # An absolute link starts again at `/`: a repeated step is no new place.
    assert list(dict.fromkeys(_below_top(steps))) == [
        *_steps(root), *(str(root / step) for step in expected)]
    assert steps[-1] == os.path.realpath(path)


@pytest.mark.parametrize("name, passed", [
    ("sub/up", ["sub", "sub/up"]),
    ("here", ["here"]),
    ("sub/up/out/c", ["sub", "sub/up", "out"]),
    ("alias/../x/file", ["alias", "real", "real/x"]),
    ("real//x/./file", ["real", "real/x"]),
    ("real/x/", ["real"]),
])
def test_trail_of_an_unclean_path_holds_its_steps_and_ends_at_the_real_path(
        root, name, passed):
    _link_all(root, {"sub/up": "..", "here": ".", "alias": "real/x"})
    path = f"{root}/{name}"

    steps = trail(path)

    assert {str(root / step) for step in passed} <= set(steps)
    assert steps[-1] == os.path.realpath(path)


@pytest.mark.parametrize("links", [
    {"a": "a"}, {"a": "b", "b": "a"}, {"a": "{root}/b", "b": "{root}/a"}, {"a": "a/x"},
])
@pytest.mark.parametrize("name", ["a", "a/file"])
def test_trail_of_a_link_loop_is_an_error(root, links, name):
    _link_all(root, links)

    with pytest.raises(OSError):
        trail(str(root / name))


def _chained(root: Path, count: int) -> str:
    """A path that is a link to a link, `count` links in all."""
    for number in range(count):
        _link(root / f"l{number}", f"l{number + 1}" if number + 1 < count else "end")
    return str(root / "l0")


def _in_a_row(root: Path, count: int) -> str:
    """A path with one link in each of `count` segments."""
    _link(root / "here", ".")
    return f"{root}{'/here' * count}/end"


@pytest.mark.parametrize("build", [_chained, _in_a_row])
def test_link_limit_counts_all_links_of_a_path(root, build):
    _write(root / "end")

    assert trail(build(root, MAX_LINKS))[-1] == str(root / "end")
    with pytest.raises(OSError):
        trail(build(root, MAX_LINKS + 1))


def test_step_that_the_system_refuses_is_an_error(root):
    with pytest.raises(OSError):
        trail(str(root / ("n" * 5_000)))


@not_as_root
def test_trail_into_a_folder_without_search_permission_is_an_error(locked):
    with pytest.raises(PermissionError):
        trail(str(locked / "file"))


# --- definition_keys --------------------------------------------------------


@pytest.mark.parametrize("text", [
    "", "\n", "# Title\n", "name: probe\n", "--\nname: probe\n--\n",
    "# Title\n\n---\nhooks: x\n---\n", "\ufeff# Title\n", "\n\nhooks: x\n",
])
def test_text_without_frontmatter_has_no_keys(text):
    assert definition_keys(text) == {}


@pytest.mark.parametrize("block, expected", [
    ("name: probe", {"name": "probe"}),
    ("name: 'other one'\ndescription: Reads logs", {
        "name": "other one", "description": "Reads logs"}),
    ("description: no name here", {"description": "no name here"}),
    ("name: a\nuser-invocable: false\nlimit: 3\ntools:\n  - Read\n  - Bash", {
        "name": "a", "user-invocable": False, "limit": 3, "tools": ["Read", "Bash"]}),
    ("name:", {"name": None}),
    ("name: a\nwebhooks: x\nhooks-dir: y", {"name": "a", "webhooks": "x", "hooks-dir": "y"}),
    ("name: hooks\ndescription: lists hooks", {
        "name": "hooks", "description": "lists hooks"}),
])
@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_readable_keys_are_returned_with_typed_values(block, expected, newline):
    text = f"---\n{block}\n---\n\nhooks: in the body\n".replace("\n", newline)

    assert definition_keys(text) == expected


@pytest.mark.parametrize("extra", [
    "metadata: {a: b}", "metadata:\n  hooks: x", "metadata:\n  name: x",
])
def test_unreadable_key_is_left_out_when_another_key_is_readable(extra):
    assert definition_keys(f"---\nname: a\n{extra}\n---\n") == {"name": "a"}
    assert definition_keys(f"---\n{extra}\nmodel: opus\n---\n") == {"model": "opus"}


@pytest.mark.parametrize("block", [
    pytest.param("name: a\nhooks: x", id="hooks text"),
    pytest.param("hooks:\nname: a", id="hooks empty"),
    pytest.param("name: a\nhooks:\n  PreToolUse:\n    - matcher: Bash", id="hooks nested"),
    pytest.param("name: a\nhooks: {Stop: []}", id="hooks flow mapping"),
    pytest.param("description: d\nhooks:\n  Stop: []", id="hooks nested, no name"),
    pytest.param("model: opus\nhooks: x", id="hooks text, no name"),
    pytest.param("hooks: x", id="hooks only"),
    pytest.param("name: {a: b}\nmodel: opus", id="name flow mapping"),
    pytest.param("name:\n  a: b\nmodel: opus", id="name nested"),
    pytest.param("{name: a, model: opus}", id="block is a flow mapping"),
    pytest.param("name: a\n\"hooks\": x", id="quoted key"),
    pytest.param("metadata: {a: b}", id="no readable key"),
    pytest.param("- name\n- model", id="list"),
    pytest.param("just text", id="text"),
    pytest.param("", id="blank"),
    pytest.param("# name: a", id="comment"),
])
@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_block_that_registers_hooks_or_is_unclear_gives_none(block, newline):
    text = f"---\n{block}\n---\n\nBody\n".replace("\n", newline)

    assert definition_keys(text) is None


@pytest.mark.parametrize("text", [
    pytest.param("---\nname: a\n", id="fence does not close"),
    pytest.param("---", id="fence only"),
    pytest.param("---\n---\n", id="empty"),
    pytest.param("----\nname: a\n---\n", id="longer fence"),
    pytest.param("--- \nname: a\nhooks: x\n---\n", id="space after the fence"),
    pytest.param("---\t\nname: a\n---\n", id="tab after the fence"),
    pytest.param("\ufeff---\nname: a\n---\n", id="BOM"),
    pytest.param("\n---\nname: a\n---\n", id="blank line first"),
    pytest.param("  ---\nname: a\n---\n", id="spaces first"),
    pytest.param("\ufeff\r\n---\r\nname: a\r\n---\r\n", id="BOM and blank line"),
])
def test_fence_that_cannot_be_read_gives_none(text):
    assert definition_keys(text) is None


# --- trash_path and journal_line --------------------------------------------


@pytest.mark.parametrize("config, run_id, source, expected", [
    ("/c", "2026-12-28T10:11:12.345678Z", "/c/hooks/old.py",
     "/c/_checkup_trash/2026-12-28/hooks/old.py"),
    ("/u/me/.claude", "2027-01-02T00:00:00.000000Z", "/u/me/.claude/skills/deep",
     "/u/me/.claude/_checkup_trash/2027-01-02/skills/deep"),
    ("/hooks/skills/my dir", "2026-02-03T23:59:59.999999Z",
     "/hooks/skills/my dir/hooks/a b.tar.gz",
     "/hooks/skills/my dir/_checkup_trash/2026-02-03/hooks/a b.tar.gz"),
])
def test_trash_path_keeps_folder_and_name_below_the_day_of_the_run(
        config, run_id, source, expected):
    assert trash_path(Path(config), run_id, source) == expected


@pytest.mark.parametrize("run_id, source, destination, expected", [
    ("2026-12-28T10:11:12.345678Z", "/c/hooks/foo", TRASHED,
     '- 2026-12-28T10:11:12.345678Z | trash | "/c/hooks/foo" -> '
     '"/c/_checkup_trash/2026-12-28/hooks/foo" | undo: test ! -e "/c/hooks/foo" && '
     'mkdir -p "/c/hooks" && mv -n "/c/_checkup_trash/2026-12-28/hooks/foo" '
     '"/c/hooks/foo"'),
    ("2027-01-02T00:00:00.000000Z", "/my dir/skills/deep", "/my dir/t/deep",
     '- 2027-01-02T00:00:00.000000Z | trash | "/my dir/skills/deep" -> '
     '"/my dir/t/deep" | undo: test ! -e "/my dir/skills/deep" && '
     'mkdir -p "/my dir/skills" && mv -n "/my dir/t/deep" "/my dir/skills/deep"'),
])
def test_journal_line_has_the_documented_format(run_id, source, destination, expected):
    assert journal_line(run_id, source, destination) == expected


# --- names_trash_path -------------------------------------------------------


def _tool_line(destination: str) -> str:
    return journal_line("2026-12-28T10:11:12.345678Z", "/c/hooks/foo", destination)


def _hand_line(destination: str) -> str:
    return f"- 2026-12-28T10:00:00Z | trash | /c/hooks/foo -> {destination} | undo: mv"


@pytest.mark.parametrize("line", [_tool_line, _hand_line])
@pytest.mark.parametrize("destination", [TRASHED, f"{TRASHED}.py", "/my dir/t/a+[b]"])
def test_tool_line_and_hand_written_line_name_their_destination(line, destination):
    assert names_trash_path(line(destination), destination) is True


@pytest.mark.parametrize("line", [_tool_line, _hand_line])
@pytest.mark.parametrize("written, asked", [
    (f"{TRASHED}.py", TRASHED),
    (f"{TRASHED}/x", TRASHED),
    (f"{TRASHED} 2", TRASHED),
    (f"/x{TRASHED}", TRASHED),
    (TRASHED[:-1], TRASHED),
    (TRASHED, f"{TRASHED}.py"),
    (f"{TRASHED}xpy", f"{TRASHED}.py"),
])
def test_line_of_a_similar_destination_does_not_name_it(line, written, asked):
    assert names_trash_path(line(written), asked) is False


@pytest.mark.parametrize("line", ["", "# Journal", f"looked at {TRASHED} today"])
def test_line_without_a_move_to_the_destination_does_not_name_it(line):
    assert names_trash_path(line, TRASHED) is False


# --- settings_lead_inside ---------------------------------------------------


def test_plain_and_absent_settings_files_lead_nowhere(tree):
    assert _leads_inside(tree) is False
    for name in LOCATIONS:
        (tree / name).unlink()
    assert _leads_inside(tree) is False


@pytest.mark.parametrize("target", [
    "c/hooks/old.py", "c/skills/deep/SKILL.md", "c/checkup-undo-log.md", "c/hooks",
    "c/_checkup_trash/2026-12-28/hooks/not-yet.py", "c/skills/trashed/settings.json",
    "c/HOOKS/not-yet.py", "c/SKILLS/x/SKILL.md", "c/_CHECKUP_TRASH/x.json",
    "c/Checkup-Undo-Log.md",
])
@pytest.mark.parametrize("name", LOCATIONS)
def test_settings_link_into_a_changed_place_is_found(tree, name, target):
    _link(tree / name, tree / target)

    assert _leads_inside(tree) is True


@pytest.mark.parametrize("target", [
    "dotfiles/settings.json", "dotfiles/hooks/x.json", "c/hooks-old/x.json",
    "c/old/hooks/x.json", "c/skills.json", "c/checkup-undo-log.md.bak",
    "c/_checkup_trash_old/x.json", "cc/hooks/x.json", "p/.claude/hooks/own.py",
])
@pytest.mark.parametrize("name", LOCATIONS)
def test_settings_link_to_another_place_is_fine(tree, name, target):
    _link(tree / name, tree / target)

    assert _leads_inside(tree) is False


def test_relative_settings_link_is_followed_from_its_own_folder(tree):
    _link(tree / "p/.claude/settings.json", "hooks/own.py")
    assert _leads_inside(tree) is False

    _link(tree / "c/settings.json", "hooks/old.py")
    assert _leads_inside(tree) is True


@pytest.mark.parametrize("name", LOCATIONS)
def test_settings_chain_that_only_passes_through_a_changed_folder_is_found(tree, name):
    _link(tree / "c/hooks/pass.json", "../../dotfiles/settings.json")
    _link(tree / name, tree / "c/hooks/pass.json")

    assert _leads_inside(tree) is True


def test_project_folder_that_is_a_link_into_a_skill_is_found(tree):
    _write(tree / "c/skills/deep/settings.json")
    _link(tree / "q/.claude", tree / "c/skills/deep")

    assert settings_lead_inside(tree / "c", tree / "q") is True


def test_config_dir_behind_a_link_is_compared_by_its_real_path(tree):
    _link(tree / "alias", tree / "c")
    assert settings_lead_inside(tree / "alias", tree / "p") is False

    _link(tree / "c/settings.json", tree / "c/hooks/old.py")
    assert settings_lead_inside(tree / "alias", tree / "p") is True


@pytest.mark.parametrize("place, inside", [
    ("hooks", "hooks/new.py"),
    ("skills", "skills/x/SKILL.md"),
    ("_checkup_trash", "_checkup_trash/2026-12-28/hooks/gone.py"),
    ("checkup-undo-log.md", "checkup-undo-log.md"),
])
def test_changed_place_behind_a_link_is_compared_by_its_real_path(tree, place, inside):
    _write(tree / "dotfiles" / inside)
    _link(tree / "d" / place, tree / "dotfiles" / place)
    _link(tree / "d/settings.json", tree / "dotfiles/settings.json")
    assert settings_lead_inside(tree / "d", tree / "p") is False

    _link(tree / "d/settings.json", tree / "dotfiles" / inside)
    assert settings_lead_inside(tree / "d", tree / "p") is True


def test_only_the_given_folders_are_examined(tree, home, monkeypatch):
    _write(home / ".claude/hooks/x.py")
    _link(home / ".claude/settings.json", "hooks/x.py")
    monkeypatch.chdir(home)

    assert _leads_inside(tree) is False
    assert settings_lead_inside(home / ".claude", tree / "p") is True


@pytest.mark.parametrize("name", LOCATIONS)
def test_settings_link_loop_counts_as_leading_inside(tree, name):
    _link(tree / name, Path(name).name)

    assert _leads_inside(tree) is True


@not_as_root
def test_settings_folder_that_cannot_be_searched_counts_as_leading_inside(tree):
    folder = tree / "p/.claude"
    folder.chmod(0)
    try:
        assert _leads_inside(tree) is True
    finally:
        folder.chmod(0o700)
