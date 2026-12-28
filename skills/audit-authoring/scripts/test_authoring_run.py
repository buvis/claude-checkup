"""Tests for the listing budget check, run and CLI of check_authoring.py."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from check_authoring import listing_budget, run
from test_authoring_checks import (
    AEGIS_NOTE,
    FIRST,
    SETTINGS_NOTE,
    add_hook,
    aegis_config,
    deny_settings,
    fenced,
    install,
    make_skill,
    touch,
)

SCRIPT = Path(__file__).resolve().parent / "check_authoring.py"
NOT_SET = "listing budget not set"
INVALID = "listing budget setting is invalid"
MANIFEST_NOTE = (
    "plugin manifest unreadable; plugin skills and aegis rules are not checked"
)
BUDGET_FIX = "shorten skill descriptions or raise skillListingBudgetFraction"
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO")


def words(count: int) -> str:
    return " ".join(["word"] * count)


def over(tokens: int, budget: str) -> str:
    return f"skill descriptions use {tokens} tokens, budget {budget} (estimate)"


def unreadable(count: int) -> str:
    return f"{count} skill descriptions unreadable, not counted"


def raw_skill(config: Path, name: str, frontmatter: str) -> Path:
    skill = config / "skills" / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(frontmatter, encoding="utf-8")
    return skill


def block_skill(config: Path, name: str, count: int, extra: str = "") -> Path:
    half = count // 2
    front = f"---\nname: {name}\n{extra}description: >-\n"
    front += f"  {words(half)}\n  {words(count - half)}\n---\n"
    return raw_skill(config, name, front)


def settings(config: Path, data: object) -> None:
    config.mkdir(parents=True, exist_ok=True)
    (config / "settings.json").write_text(json.dumps(data), encoding="utf-8")


def budget(config: Path, fraction: object) -> None:
    settings(config, {"skillListingBudgetFraction": fraction})


def titles(report: dict) -> list[str]:
    return [finding["title"] for finding in report["findings"]]


def brief(found: list) -> list[tuple[str, str, str, str]]:
    return [(f.severity, f.title, f.fix, f.audit) for f in found]


@pytest.mark.parametrize("descriptions", [[], ["one two"], [words(500)]])
def test_unset_fraction_is_one_info(descriptions: list[str]) -> None:
    found = listing_budget(descriptions, None)

    assert [(f.severity, f.title, f.audit) for f in found] == [
        ("INFO", NOT_SET, "authoring")
    ]


@pytest.mark.parametrize(
    ("descriptions", "fraction", "tokens", "shown"),
    [
        ([words(20), words(20)], 0.0001, 52, "20"),
        ([words(16)], 0.0001, 21, "20"),
        (["a\nb\tc  d e", "f g h i j"], 0.0000625, 13, "12.5"),
        ([words(10)], 0.000065, 13, "12.999999999999998"),
        (["one", "two"], 0.0000125, 3, "2.5"),
        ([words(80000), words(80000)], 1, 208000, "200000"),
    ],
)
def test_over_budget_is_one_medium_with_estimate_and_budget(
    descriptions: list[str], fraction: float, tokens: int, shown: str
) -> None:
    found = listing_budget(descriptions, fraction)

    assert brief(found) == [
        ("MEDIUM", over(tokens, shown), BUDGET_FIX, "authoring")
    ]


@pytest.mark.parametrize(
    ("descriptions", "fraction"),
    [
        pytest.param([words(15)], 0.0001, id="equal-to-budget"),
        pytest.param([words(9)], 0.0000625, id="under-fractional-budget"),
        pytest.param([], 0.0001, id="no-descriptions"),
        pytest.param([words(20), words(20)], 1, id="integer-fraction"),
        pytest.param([words(20)], 2, id="other-integer-fraction"),
    ],
)
def test_within_budget_yields_nothing(
    descriptions: list[str], fraction: float
) -> None:
    assert listing_budget(descriptions, fraction) == []


@pytest.mark.parametrize(("count", "tokens"), [(20, 52), (30, 78)])
def test_block_scalar_descriptions_over_the_settings_budget_are_one_medium(
    tmp_path: Path, count: int, tokens: int
) -> None:
    budget(tmp_path, 0.0001)
    block_skill(tmp_path, "one", count)
    block_skill(tmp_path, "two", count, "disable-model-invocation: true\n")

    report = run(tmp_path)

    assert report["audit"] == "authoring"
    assert report["scanned"] == {"config_dir": str(tmp_path), "skills": 2}
    assert [
        (f["severity"], f["title"], f["fix"], f["audit"]) for f in report["findings"]
    ] == [("MEDIUM", over(tokens, "20"), BUDGET_FIX, "authoring")]
    assert report["summary"] == {**dict.fromkeys(SEVERITIES, 0), "MEDIUM": 1}


def test_absent_budget_key_is_one_info_and_no_medium(tmp_path: Path) -> None:
    settings(tmp_path, {"model": "x"})
    (tmp_path / "settings.local.json").write_text(
        '{"skillListingBudgetFraction": 0.0001}'
    )
    block_skill(tmp_path, "one", 20)
    block_skill(tmp_path, "two", 20)

    report = run(tmp_path)

    assert titles(report) == [NOT_SET]
    assert report["summary"] == {**dict.fromkeys(SEVERITIES, 0), "INFO": 1}


def test_integer_fraction_in_settings_is_a_valid_budget(tmp_path: Path) -> None:
    budget(tmp_path, 1)
    block_skill(tmp_path, "one", 20)

    assert titles(run(tmp_path)) == []


@pytest.mark.parametrize(
    "value",
    [True, False, 0, -0.5, "0.1", None, [0.1], float("nan"), float("inf")],
)
def test_invalid_budget_value_is_one_info_in_place_of_not_set(
    tmp_path: Path, value: object
) -> None:
    budget(tmp_path, value)
    block_skill(tmp_path, "one", 20)

    report = run(tmp_path)

    assert titles(report) == [INVALID]
    assert report["findings"][0]["severity"] == "INFO"


@pytest.mark.parametrize("content", [b"{not json", b"\xff\xfe", b"[1]"])
def test_unreadable_settings_reports_only_the_unreadable_info(
    tmp_path: Path, content: bytes
) -> None:
    block_skill(tmp_path, "one", 20)
    block_skill(tmp_path, "two", 20)
    (tmp_path / "settings.json").write_bytes(content)

    assert titles(run(tmp_path)) == [SETTINGS_NOTE]


@pytest.mark.parametrize(
    "frontmatters",
    [
        pytest.param(['---\ndescription: "a" b\n---\n'], id="description-complex"),
        pytest.param(
            [
                "---\n- a\n- b\n---\n",
                "---\njust text\n---\n",
                '---\n"quoted": x\ndescription: hidden\n---\n',
            ],
            id="not-a-mapping-or-whole-block-complex",
        ),
    ],
)
def test_unreadable_descriptions_are_counted_in_one_info(
    tmp_path: Path, frontmatters: list[str]
) -> None:
    budget(tmp_path, 0.0001)
    for index, front in enumerate(frontmatters):
        raw_skill(tmp_path, f"bad{index}", front)
    block_skill(tmp_path, "good", 20)

    report = run(tmp_path)

    assert [(f["severity"], f["title"]) for f in report["findings"]] == [
        ("MEDIUM", over(26, "20")),
        ("INFO", unreadable(len(frontmatters))),
    ]
    assert report["scanned"]["skills"] == len(frontmatters) + 1


@pytest.mark.parametrize(
    "frontmatter",
    [
        "no frontmatter at all\n",
        "---\nname: x\n---\n",
        "---\ndescription: true\n---\n",
        "---\ndescription: 7\n---\n",
        f"---\ndescription:\n  - {words(30)}\n---\n",
        '---\nname: "a" b\ndescription: short text\n---\n',
    ],
)
def test_absent_or_non_text_description_is_ignored_not_unreadable(
    tmp_path: Path, frontmatter: str
) -> None:
    budget(tmp_path, 0.0001)
    raw_skill(tmp_path, "odd", frontmatter)

    assert titles(run(tmp_path)) == []


def plugin_skill(config: Path, body: str, version: str = "1.0.0") -> Path:
    plugin = config / "plugins" / "cache" / "market" / "tool" / version
    return make_skill(plugin / "skills", body, "helper")


def test_plugin_skills_are_scanned_and_their_descriptions_counted(
    tmp_path: Path,
) -> None:
    budget(tmp_path, 0.0000125)
    plugin_skill(tmp_path, "")
    install(tmp_path, {"tool@market": "1.0.0"})

    report = run(tmp_path)

    assert report["scanned"]["skills"] == 1
    assert titles(report) == [over(4, "2.5")]


@pytest.mark.parametrize(
    "manifest",
    [None, "{not json", "[1]", '{"plugins": []}'],
)
def test_cached_plugins_without_a_usable_manifest_are_noted(
    tmp_path: Path, manifest: str | None
) -> None:
    budget(tmp_path, 1)
    plugin_skill(tmp_path, "`scripts/gone.py`\n")
    if manifest is not None:
        (tmp_path / "plugins" / "installed_plugins.json").write_text(manifest)

    report = run(tmp_path)

    assert [(f["severity"], f["title"], f["audit"]) for f in report["findings"]] == [
        ("INFO", MANIFEST_NOTE, "authoring")
    ]


@pytest.mark.parametrize("cached", [True, False])
def test_valid_empty_manifest_is_not_reported_as_unreadable(
    tmp_path: Path, cached: bool
) -> None:
    budget(tmp_path, 1)
    if cached:
        plugin_skill(tmp_path, "")
    install(tmp_path, {})

    assert titles(run(tmp_path)) == []


def test_missing_config_dir_reports_only_the_unset_budget(tmp_path: Path) -> None:
    report = run(tmp_path / "absent")

    assert report["scanned"] == {"config_dir": str(tmp_path / "absent"), "skills": 0}
    assert titles(report) == [NOT_SET]


def test_run_reports_every_check_sorted_by_severity(tmp_path: Path) -> None:
    deny_settings(tmp_path, "Bash(curl:*)")
    body = fenced(
        "curl x",
        "${CLAUDE_PLUGIN_ROOT}/skills/helper/scripts/run.sh",
    )
    body += "`scripts/gone.py` `${CLAUDE_PLUGIN_ROOT}/lib/here.py`\n"
    skill = plugin_skill(tmp_path, body)
    touch(skill, "scripts/run.sh", "CHANGELOG.md")
    (skill / "scripts" / "run.sh").chmod(0o644)
    touch(skill.parents[1], "lib/here.py")
    install(tmp_path, {"tool@market": "1.0.0"})

    report = run(tmp_path)

    assert [(f["severity"], f["title"], f["line"]) for f in report["findings"]] == [
        ("HIGH", "skill references missing path scripts/gone.py", FIRST + 4),
        ("MEDIUM", "instruction runs curl, denied by settings", FIRST + 1),
        ("LOW", "script scripts/run.sh is run by path but is not executable", None),
        ("LOW", "skill dir holds CHANGELOG.md", None),
        ("INFO", NOT_SET, None),
    ]
    assert report["summary"] == {
        "CRITICAL": 0,
        "HIGH": 1,
        "MEDIUM": 1,
        "LOW": 2,
        "INFO": 1,
    }


def test_plugin_skill_findings_go_to_the_source_repo(tmp_path: Path) -> None:
    make_skill(tmp_path / "skills", "`scripts/mine.py`\n", "helper")
    own = [(f["title"], f["fix"]) for f in run(tmp_path)["findings"]]
    body = fenced("${CLAUDE_PLUGIN_ROOT}/skills/helper/scripts/run.sh")
    skill = plugin_skill(tmp_path, body + "`scripts/gone.py`\n")
    touch(skill, "scripts/run.sh", "CHANGELOG.md")
    (skill / "scripts" / "run.sh").chmod(0o644)
    install(tmp_path, {"tool@market": "1.0.0"})

    found = [(f["title"], f["fix"]) for f in run(tmp_path)["findings"]]

    source_fix = "report it to the source repo of the plugin"
    assert sorted(pair for pair in found if pair not in own) == [
        ("script scripts/run.sh is run by path but is not executable", source_fix),
        ("skill dir holds CHANGELOG.md", source_fix),
        ("skill references missing path scripts/gone.py", source_fix),
    ]
    assert [pair for pair in found if pair in own] == own
    assert len(own) == 2
    assert source_fix not in [fix for _, fix in own]


@pytest.mark.parametrize("skills", [0, 3])
def test_deny_notes_are_added_once_whatever_the_skill_count(
    tmp_path: Path, skills: int
) -> None:
    budget(tmp_path, 1)
    aegis_config(tmp_path, "DENY = {\n")
    for index in range(skills):
        make_skill(tmp_path / "skills", "", f"s{index}")

    assert titles(run(tmp_path)) == [AEGIS_NOTE]


def cli(*args: str, env_config: Path, script: Path = SCRIPT):
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        timeout=60,
        env={**os.environ, "CLAUDE_CONFIG_DIR": str(env_config)},
    )


def test_cli_config_flag_overrides_the_environment(tmp_path: Path) -> None:
    chosen, other = tmp_path / "chosen", tmp_path / "other"
    make_skill(chosen / "skills", "`scripts/gone.py`\n")

    result = cli("--config", str(chosen), env_config=other)

    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report == run(chosen)
    assert report["summary"]["HIGH"] == 1
    assert result.stdout.startswith('{\n  "')


@pytest.mark.parametrize("count", [0, 2])
def test_cli_defaults_to_the_config_dir_from_the_environment(
    tmp_path: Path, count: int
) -> None:
    for index in range(count):
        make_skill(tmp_path / "skills", "", f"s{index}")

    result = cli(env_config=tmp_path)

    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["scanned"] == {
        "config_dir": str(tmp_path),
        "skills": count,
    }


def test_cli_unparseable_aegis_hook_is_one_info_and_settings_words_are_checked(
    tmp_path: Path,
) -> None:
    deny_settings(tmp_path, "Bash(curl:*)")
    install(tmp_path, {"aegis@market": "1.0.0"})
    add_hook(tmp_path, "DENY = {\n")
    make_skill(tmp_path / "skills", fenced("curl x", "head f"))

    result = cli("--config", str(tmp_path), env_config=tmp_path)

    assert result.returncode == 0, result.stderr
    found = json.loads(result.stdout)["findings"]
    assert [(f["severity"], f["title"]) for f in found] == [
        ("MEDIUM", "instruction runs curl, denied by settings"),
        ("INFO", AEGIS_NOTE),
        ("INFO", NOT_SET),
    ]


def test_cli_fails_loudly_when_the_shared_lib_is_absent(tmp_path: Path) -> None:
    root = tmp_path.resolve() / "plugin"
    scripts = root / "skills" / "audit-authoring" / "scripts"
    scripts.mkdir(parents=True)
    shutil.copy(SCRIPT, scripts)

    result = cli(env_config=tmp_path, script=scripts / SCRIPT.name)

    assert result.returncode != 0
    assert result.stdout == ""
    assert str(root / "lib") in result.stderr


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs named pipes")
@pytest.mark.parametrize(
    ("pipe", "note"),
    [
        ("settings.json", SETTINGS_NOTE),
        ("skills/demo/SKILL.md", unreadable(1)),
        ("plugins/installed_plugins.json", MANIFEST_NOTE),
        ("plugins/cache/market/aegis/1.0.0/hooks/prefer_tools.py", AEGIS_NOTE),
    ],
)
def test_a_named_pipe_in_place_of_a_file_is_noted_without_hanging_the_audit(
    tmp_path: Path, pipe: str, note: str
) -> None:
    aegis_config(tmp_path, "DENY = {}")
    target = tmp_path / pipe
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.unlink()
    os.mkfifo(target)

    result = cli(env_config=tmp_path)

    assert result.returncode == 0, result.stderr
    found = json.loads(result.stdout)["findings"]
    assert ("INFO", note) in [(f["severity"], f["title"]) for f in found]
