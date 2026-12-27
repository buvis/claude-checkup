"""Tests for the skill discovery and dead reference checks of check_authoring.py."""

from __future__ import annotations

import json
import os
import shlex
from pathlib import Path

import pytest

from check_authoring import dead_references, discover_skills, non_executable_scripts

REPO = Path(__file__).resolve().parents[3]
CONVENTIONS = "reference/" + "conventions" + ".md"
HEADER = "---\nname: demo\ndescription: Does a thing.\n---\n"
FIRST = 5  # file line of the first body line
DEAD_FIX = "create the file or correct the path"
CHANGELOG_FIX = "move the history to the repo CHANGELOG and delete this file"


def make_skill(root: Path, body: str, name: str = "demo") -> Path:
    skill = root / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(HEADER + body, encoding="utf-8")
    return skill


def touch(root: Path, *relatives: str) -> None:
    for relative in relatives:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("x")


def title(path: str) -> str:
    return f"skill references missing path {path}"


def dead(skill: Path, plugin_root: Path | None = None) -> list[tuple[str, int]]:
    found = dead_references(skill, plugin_root)
    return sorted((f.title, f.line) for f in found)


def expected(*pairs: tuple[str, int]) -> list[tuple[str, int]]:
    return sorted((title(path), line) for path, line in pairs)


@pytest.mark.parametrize("name", ["demo", "other"])
def test_missing_paths_are_reported_as_high_findings(tmp_path: Path, name: str) -> None:
    body = f"Run `scripts/missing.py` now.\n\n```bash\ncat {CONVENTIONS}\n```\n"
    skill = make_skill(tmp_path, body, name)

    found = sorted(dead_references(skill, None), key=lambda f: f.line)

    assert [
        (f.severity, f.title, f.fix, f.file, f.line, f.audit) for f in found
    ] == [
        ("HIGH", title(path), DEAD_FIX, str(skill / "SKILL.md"), line, "authoring")
        for path, line in (("scripts/missing.py", FIRST), (CONVENTIONS, FIRST + 3))
    ]


def test_existing_targets_of_every_prefix_are_not_reported(tmp_path: Path) -> None:
    plugin = tmp_path / "plugin"
    body = (
        "`scripts/a.py` `references/b.md` `assets/c.png`\n"
        f"`{CONVENTIONS}` `${{CLAUDE_SKILL_DIR}}/scripts/a.py`\n"
        "`${CLAUDE_PLUGIN_ROOT}/lib/d.py`\n"
    )
    skill = make_skill(plugin / "skills", body)
    touch(skill, "scripts/a.py", "references/b.md", "assets/c.png", CONVENTIONS)
    touch(plugin, "lib/d.py")

    assert dead_references(skill, plugin) == []


def test_missing_targets_of_every_prefix_are_reported_as_written(
    tmp_path: Path,
) -> None:
    words = [
        "scripts/a.py",
        "references/b.md",
        "reference/c.md",
        "assets/d.png",
        "${CLAUDE_SKILL_DIR}/e.py",
        "${CLAUDE_PLUGIN_ROOT}/lib/f.py",
    ]
    skill = make_skill(tmp_path, "".join(f"`{word}`\n" for word in words))

    assert dead(skill, tmp_path) == expected(
        *((word, FIRST + offset) for offset, word in enumerate(words))
    )


def test_placeholders_and_near_miss_words_are_not_reported(tmp_path: Path) -> None:
    body = (
        "`scripts/<name>.py` `references/*.md` `assets/{a,b}.png`\n"
        "`${CLAUDE_SKILL_DIR}/<file>` `${CLAUDE_PLUGIN_ROOT}/skills/*/x.py`\n"
        "`${CLAUDE_SKILL_DIR}/scripts/{x}.py`\n"
        "`myscripts/a.py` `script/a.py` `docs/references/b.md` `asset/c.png`\n"
        "`./scripts/a.py` `x=assets/c.png` `$CLAUDE_SKILL_DIR/a.py`\n"
        "Plain prose names scripts/gone.py outside any code.\n"
    )
    skill = make_skill(tmp_path, body)

    assert dead_references(skill, tmp_path) == []


@pytest.mark.parametrize(
    ("written", "path"),
    [
        ('"scripts/a.py",', "scripts/a.py"),
        ("'references/b.md';", "references/b.md"),
        ("([assets/c.png]).", "assets/c.png"),
        ('scripts/d.py)."}:', "scripts/d.py"),
        ("scripts/e.py:12).", "scripts/e.py"),
        ("references/f.md#set-up", "references/f.md"),
        ("scripts/g.py:abc", "scripts/g.py:abc"),
    ],
)
def test_surrounding_punctuation_line_numbers_and_anchors_are_stripped(
    tmp_path: Path, written: str, path: str
) -> None:
    skill = make_skill(tmp_path, f"```\nsee {written}\n```\n")

    assert dead(skill) == expected((path, FIRST + 1))

    touch(skill, path)
    assert dead(skill) == []


def test_one_finding_per_path_and_line(tmp_path: Path) -> None:
    body = "`scripts/a.py` `scripts/a.py:3` `scripts/b.py`\n`scripts/a.py`\n"
    skill = make_skill(tmp_path, body)

    assert dead(skill) == expected(
        ("scripts/a.py", FIRST),
        ("scripts/b.py", FIRST),
        ("scripts/a.py", FIRST + 1),
    )


@pytest.mark.parametrize(
    ("body", "offsets"),
    [
        pytest.param("```\nscripts/x\n```\nscripts/no\n", [1], id="backtick"),
        pytest.param("  ~~~sh\n  scripts/x\n  ~~~\nscripts/no\n", [1], id="tilde"),
        pytest.param("~~~ a`b\nscripts/x\n~~~\n", [1], id="tilde-info-backtick"),
        pytest.param("``` a`b\nscripts/no\n", [], id="backtick-info-backtick"),
        pytest.param("``\nscripts/no\n", [], id="two-ticks"),
        pytest.param(
            "````\n```\nscripts/x\n````\nscripts/no\n", [2], id="shorter-no-close"
        ),
        pytest.param("```\n`````\nscripts/no\n", [], id="longer-closes"),
        pytest.param("```\n~~~\nscripts/x\n```\n", [2], id="other-char-no-close"),
        pytest.param("```\n``` end\nscripts/x\n```\n", [2], id="text-no-close"),
        pytest.param("```\n\nscripts/x\n", [2], id="unclosed"),
    ],
)
def test_only_fenced_lines_are_read_as_code(
    tmp_path: Path, body: str, offsets: list[int]
) -> None:
    skill = make_skill(tmp_path, body)

    assert dead(skill) == expected(*(("scripts/x", FIRST + n) for n in offsets))


def test_frontmatter_is_not_scanned(tmp_path: Path) -> None:
    skill = make_skill(tmp_path, "")
    (skill / "SKILL.md").write_text(
        "---\nname: demo\ndescription: Runs `scripts/front.py`.\n---\n"
        "`scripts/body.py`\n"
    )

    assert dead(skill) == expected(("scripts/body.py", 5))


def test_each_placeholder_resolves_against_its_own_root(tmp_path: Path) -> None:
    plugin = tmp_path / "plugin"
    body = (
        "`${CLAUDE_PLUGIN_ROOT}/scripts/only-skill.py`\n"
        "`${CLAUDE_SKILL_DIR}/scripts/only-plugin.py`\n"
        "`scripts/only-plugin.py`\n"
    )
    skill = make_skill(plugin / "skills", body)
    touch(skill, "scripts/only-skill.py")
    touch(plugin, "scripts/only-plugin.py")

    found = dead_references(skill, plugin)

    assert {f.severity for f in found} == {"HIGH"}
    assert dead(skill, plugin) == expected(
        ("${CLAUDE_PLUGIN_ROOT}/scripts/only-skill.py", FIRST),
        ("${CLAUDE_SKILL_DIR}/scripts/only-plugin.py", FIRST + 1),
        ("scripts/only-plugin.py", FIRST + 2),
    )


def test_plugin_root_paths_are_skipped_without_a_plugin_root(tmp_path: Path) -> None:
    skill = make_skill(tmp_path, "`${CLAUDE_PLUGIN_ROOT}/gone.py` `scripts/a.py`\n")

    assert dead(skill, None) == expected(("scripts/a.py", FIRST))


def test_relative_paths_do_not_resolve_against_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    skill = make_skill(tmp_path, "`scripts/a.py`\n")
    touch(tmp_path / "cwd", "scripts/a.py")
    monkeypatch.chdir(tmp_path / "cwd")

    assert dead(skill) == expected(("scripts/a.py", FIRST))


def test_oserror_on_an_existence_check_yields_no_finding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    skill = make_skill(tmp_path, "`scripts/locked.py` `scripts/gone.py`\n")
    real_stat, real_path_stat = os.stat, Path.stat

    def fail(path: object) -> None:
        if str(path).endswith("locked.py"):
            raise OSError(5, "Input/output error", str(path))

    def stat(path, *args, **kwargs):
        fail(path)
        return real_stat(path, *args, **kwargs)

    def path_stat(self, *args, **kwargs):
        fail(self)
        return real_path_stat(self, *args, **kwargs)

    monkeypatch.setattr(os, "stat", stat)
    monkeypatch.setattr(Path, "stat", path_stat)

    assert dead(skill) == expected(("scripts/gone.py", FIRST))


def test_missing_or_unreadable_skill_file_yields_nothing(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    unreadable = tmp_path / "unreadable"
    (unreadable / "SKILL.md").mkdir(parents=True)

    assert dead_references(empty, None) == []
    assert dead_references(unreadable, tmp_path) == []
    assert dead_references(make_skill(tmp_path, ""), None) == []


def test_undecodable_bytes_do_not_hide_dead_paths(tmp_path: Path) -> None:
    skill = make_skill(tmp_path, "")
    (skill / "SKILL.md").write_bytes(b"\xff\xfe bad\n`scripts/a.py`\n")

    assert dead(skill) == expected(("scripts/a.py", 2))


def test_changelog_in_skill_dir_is_low_and_readme_is_not_flagged(
    tmp_path: Path,
) -> None:
    flagged = make_skill(tmp_path, "", "flagged")
    touch(flagged, "CHANGELOG.md", "README.md")
    clean = make_skill(tmp_path, "", "clean")
    touch(clean, "README.md", "CHANGELOG.txt", "OLD-CHANGELOG.md")

    found = dead_references(flagged, None)

    assert [
        (f.severity, f.title, f.fix, f.file, f.line, f.audit) for f in found
    ] == [
        (
            "LOW",
            "skill dir holds CHANGELOG.md",
            CHANGELOG_FIX,
            str(flagged / "CHANGELOG.md"),
            None,
            "authoring",
        )
    ]
    assert dead_references(clean, None) == []


def test_this_repos_skills_have_no_dead_references() -> None:
    skills = sorted(path.parent for path in (REPO / "skills").glob("*/SKILL.md"))

    assert len(skills) > 1
    assert [f for skill in skills for f in dead_references(skill, REPO)] == []


def install(config: Path, versions: dict[str, str]) -> None:
    records = {key: [{"version": version}] for key, version in versions.items()}
    manifest = config / "plugins" / "installed_plugins.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps({"version": 2, "plugins": records}))


@pytest.mark.parametrize(("first", "second"), [("1.0.0", "2.0.0"), ("9.1", "0.3")])
def test_discovers_sorted_personal_and_active_plugin_skills(
    tmp_path: Path, first: str, second: str
) -> None:
    config = tmp_path / "config"
    cache = config / "plugins" / "cache" / "market"
    zulu = make_skill(config / "skills", "", "zulu")
    alpha = make_skill(config / "skills", "", "alpha")
    one, two = cache / "one" / first, cache / "two" / second
    c = make_skill(two / "skills", "", "c")
    b = make_skill(one / "skills", "", "b")
    a = make_skill(one / "skills", "", "a")
    make_skill(cache / "one" / second / "skills", "", "stale")
    make_skill(cache / "orphan" / first / "skills", "", "orphaned")
    make_skill(zulu, "", "nested")
    make_skill(a, "", "nested")
    touch(config, "skills/no-skill-file/README.md")
    install(config, {"one@market": first, "two@market": second})

    found = discover_skills(config)

    # The order between the personal and the plugin group is not pinned.
    assert len(found) == 5
    assert [pair for pair in found if pair[1] is None] == [
        (alpha, None),
        (zulu, None),
    ]
    assert [pair for pair in found if pair[1] is not None] == [
        (a, one),
        (b, one),
        (c, two),
    ]
    assert discover_skills(config) == found


def test_config_without_skills_or_plugins_discovers_nothing(tmp_path: Path) -> None:
    assert discover_skills(tmp_path) == []
    assert discover_skills(tmp_path / "absent") == []


def add_script(skill: Path, relative: str, mode: int = 0o644) -> Path:
    touch(skill, relative)
    (skill / relative).chmod(mode)
    return skill / relative


def fenced(*lines: str) -> str:
    return "```bash\n" + "".join(f"{line}\n" for line in lines) + "```\n"


def flagged_files(skill: Path, plugin_root: Path | None = None) -> list[str]:
    return sorted(f.file for f in non_executable_scripts(skill, plugin_root))


def test_each_non_executable_script_run_by_path_is_one_low_finding(
    tmp_path: Path,
) -> None:
    body = fenced("scripts/run.sh --all", "  ./scripts/sub/deep.py", "scripts/run.sh")
    skill = make_skill(tmp_path / "my skills", body)
    run = add_script(skill, "scripts/run.sh")
    deep = add_script(skill, "scripts/sub/deep.py", 0o600)

    found = sorted(non_executable_scripts(skill), key=lambda f: f.title)

    assert [
        (f.severity, f.title, f.fix, f.file, f.line, f.audit) for f in found
    ] == [
        (
            "LOW",
            f"script {rel} is run by path but is not executable",
            f"chmod +x {shlex.quote(str(path))}",
            str(path),
            None,
            "authoring",
        )
        for rel, path in (("scripts/run.sh", run), ("scripts/sub/deep.py", deep))
    ]


@pytest.mark.parametrize(
    ("mode", "count"),
    [(0o644, 1), (0o600, 1), (0o755, 0), (0o744, 0), (0o654, 0), (0o645, 0)],
)
def test_any_execute_bit_makes_a_script_executable(
    tmp_path: Path, mode: int, count: int
) -> None:
    skill = make_skill(tmp_path, fenced("scripts/run.sh"))
    add_script(skill, "scripts/run.sh", mode)

    assert len(non_executable_scripts(skill)) == count


@pytest.mark.parametrize(
    "line",
    [
        '"scripts/run.sh" --flag',
        "'./scripts/run.sh'",
        "${CLAUDE_SKILL_DIR}/scripts/run.sh",
        '"${CLAUDE_SKILL_DIR}/scripts/run.sh" arg',
        "${CLAUDE_PLUGIN_ROOT}/skills/demo/scripts/run.sh",
        "~/plugin/skills/demo/scripts/run.sh",
        "{skill}/scripts/run.sh",
        "{skill}/scripts/../scripts/run.sh",
        "{link}",
    ],
)
def test_every_way_of_naming_the_file_as_first_word_is_flagged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, line: str
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    plugin = tmp_path / "plugin"
    link = tmp_path / "shortcut"
    skill = plugin / "skills" / "demo"
    word = line.replace("{skill}", str(skill)).replace("{link}", str(link))
    make_skill(plugin / "skills", fenced(word))
    script = add_script(skill, "scripts/run.sh")
    link.symlink_to(script)

    assert flagged_files(skill, plugin) == [str(script)]


@pytest.mark.parametrize(
    "line",
    [
        "python3 scripts/run.sh",
        "bash ${CLAUDE_SKILL_DIR}/scripts/run.sh",
        "echo ./scripts/run.sh",
        "run.sh",
        "scripts/run.sh.bak",
        "myscripts/run.sh",
        "other/scripts/run.sh",
        "../demo/scripts/run.sh",
        "$CLAUDE_SKILL_DIR/scripts/run.sh",
        "$HOME/demo/scripts/run.sh",
        "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh",
        "~/.claude/skills/demo/scripts/run.sh",
        "/scripts/run.sh",
    ],
)
def test_lines_that_do_not_run_this_very_file_are_not_flagged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, line: str
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    plugin = tmp_path / "plugin"
    skill = make_skill(plugin / "skills", fenced(line))
    add_script(skill, "scripts/run.sh")
    add_script(plugin, "scripts/run.sh", 0o755)
    add_script(tmp_path / ".claude" / "skills" / "demo", "scripts/run.sh", 0o755)

    assert non_executable_scripts(skill, plugin) == []


def test_plugin_root_word_matches_nothing_without_a_plugin_root(
    tmp_path: Path,
) -> None:
    skill = make_skill(tmp_path, fenced("${CLAUDE_PLUGIN_ROOT}/demo/scripts/run.sh"))
    script = add_script(skill, "scripts/run.sh")

    assert flagged_files(skill, tmp_path) == [str(script)]
    assert non_executable_scripts(skill, None) == []


def test_only_the_same_named_skill_that_is_run_is_flagged(tmp_path: Path) -> None:
    first, second = tmp_path / "one" / "demo", tmp_path / "two" / "demo"
    body = fenced(f"{first}/scripts/run.sh")
    make_skill(first.parent, body)
    make_skill(second.parent, body)
    script = add_script(first, "scripts/run.sh")
    add_script(second, "scripts/run.sh")

    assert flagged_files(first) == [str(script)]
    assert non_executable_scripts(second) == []


def test_interpreted_and_unrun_scripts_and_readme_are_not_flagged(
    tmp_path: Path,
) -> None:
    body = "Inline `scripts/x.py` and prose scripts/x.py run nothing.\n" + fenced(
        "python3 ${CLAUDE_SKILL_DIR}/scripts/x.py",
        "python3 -m pytest scripts/test_x.py",
        "",
    )
    skill = make_skill(tmp_path, body)
    add_script(skill, "scripts/x.py")
    add_script(skill, "scripts/test_x.py")
    add_script(skill, "README.md")

    assert non_executable_scripts(skill) == []


def test_skill_without_scripts_or_skill_file_yields_nothing(tmp_path: Path) -> None:
    no_scripts = make_skill(tmp_path, fenced("scripts/run.sh"))
    no_skill_file = tmp_path / "bare"
    add_script(no_skill_file, "scripts/run.sh")

    assert non_executable_scripts(no_scripts) == []
    assert non_executable_scripts(no_skill_file) == []


def test_unresolvable_first_word_does_not_hide_other_scripts(tmp_path: Path) -> None:
    loop = tmp_path / "loop"
    loop.symlink_to(loop)
    skill = make_skill(tmp_path, fenced(str(loop), "/nul\0byte", "scripts/run.sh"))
    script = add_script(skill, "scripts/run.sh")

    assert flagged_files(skill) == [str(script)]


def test_oserror_on_stat_yields_no_finding_for_that_script(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    skill = make_skill(tmp_path, fenced("scripts/locked.sh", "scripts/open.sh"))
    add_script(skill, "scripts/locked.sh")
    script = add_script(skill, "scripts/open.sh")
    real_stat, real_path_stat = os.stat, Path.stat

    def fail(path: object) -> None:
        if str(path).endswith("locked.sh"):
            raise OSError(5, "Input/output error", str(path))

    def stat(path, *args, **kwargs):
        fail(path)
        return real_stat(path, *args, **kwargs)

    def path_stat(self, *args, **kwargs):
        fail(self)
        return real_path_stat(self, *args, **kwargs)

    monkeypatch.setattr(os, "stat", stat)
    monkeypatch.setattr(Path, "stat", path_stat)

    assert flagged_files(skill) == [str(script)]
