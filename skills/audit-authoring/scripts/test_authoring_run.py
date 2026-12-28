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
INVALID = "listing budget setting is invalid"
MANIFEST_NOTE = (
    "plugin manifest unreadable; plugin skills and aegis rules are not checked"
)
BUDGET_FIX = (
    "shorten descriptions, hide a skill with disable-model-invocation: true, "
    "or raise skillListingBudgetFraction; /doctor shows the estimate of Claude Code"
)
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO")
HIDDEN = "disable-model-invocation: true\n"


@pytest.fixture(autouse=True)
def _no_model_in_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)


def words(count: int) -> str:
    return " ".join(["word"] * count)


def over(size: int, limit: int) -> str:
    return (
        f"the skill listing needs {size} characters, its budget is {limit} (estimate)"
    )


def unreadable(count: int) -> str:
    return f"{count} skill descriptions unreadable, not fully counted"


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


def many_skills(config: Path, count: int, length: int = 175, extra: str = "") -> None:
    for index in range(count):
        front = f"---\n{extra}description: {'d' * length}\n---\n"
        raw_skill(config, f"s{index:03}", front)


def settings(config: Path, data: object) -> None:
    config.mkdir(parents=True, exist_ok=True)
    (config / "settings.json").write_text(json.dumps(data), encoding="utf-8")


def budget(config: Path, fraction: object) -> None:
    settings(config, {"skillListingBudgetFraction": fraction})


def titles(report: dict) -> list[str]:
    return [finding["title"] for finding in report["findings"]]


def brief(found: list) -> list[tuple[str, str, str, str]]:
    return [(f.severity, f.title, f.fix, f.audit) for f in found]


@pytest.mark.parametrize(
    ("count", "length", "expected"),
    [
        pytest.param(0, 0, [], id="no-skills"),
        pytest.param(20, 1176, [], id="equal-to-default-budget"),
        pytest.param(20, 1177, [over(30020, 30000)], id="over-default-budget"),
    ],
)
def test_unset_fraction_is_one_percent(
    tmp_path: Path, count: int, length: int, expected: list[str]
) -> None:
    many_skills(tmp_path, count, length)

    assert titles(run(tmp_path)) == expected


@pytest.mark.parametrize(
    ("count", "fraction", "model", "size", "limit"),
    [
        pytest.param(40, None, None, 13660, None, id="40-default"),
        pytest.param(150, None, None, 33900, 30000, id="150-default"),
        pytest.param(150, 0.02, None, 33900, None, id="150-raised"),
        pytest.param(40, 0.005, None, 13660, None, id="40-lowered"),
        pytest.param(40, None, "claude-opus-4-5", 13660, 8000, id="40-older"),
        pytest.param(150, 0.03, "claude-opus-4-5", 33900, 24000, id="150-older"),
        pytest.param(150, 0.005, "claude-opus-4-6[1m]", 33900, 20000, id="150-1m"),
        pytest.param(40, 0.005, None, None, None, id="40-hidden"),
    ],
)
def test_listing_warning_matches_the_client(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    count: int,
    fraction: float | None,
    model: str | None,
    size: int | None,
    limit: int | None,
) -> None:
    """`size` None hides all skills; `limit` None expects no finding."""
    many_skills(tmp_path, count, extra=HIDDEN if size is None else "")
    if fraction is not None:
        budget(tmp_path, fraction)
    if model is not None:
        monkeypatch.setenv("ANTHROPIC_MODEL", model)

    report = run(tmp_path)

    expected = [] if limit is None else [("MEDIUM", over(size, limit))]
    assert [(f["severity"], f["title"]) for f in report["findings"]] == expected
    assert report["scanned"]["skills"] == count


@pytest.mark.parametrize(
    ("data", "environment", "limit"),
    [
        ({"model": "claude-opus-4-5"}, None, 8000),
        ({"env": {"ANTHROPIC_MODEL": "claude-opus-4-5"}}, None, 8000),
        ({"model": "opus"}, "claude-opus-4-5", 8000),
        ({"model": "claude-opus-4-5"}, "opus", None),
        (
            {"env": {"ANTHROPIC_MODEL": "claude-opus-4-5"}, "model": "opus"},
            None,
            8000,
        ),
        (
            {"env": {"ANTHROPIC_MODEL": "opus"}, "model": "claude-opus-4-5"},
            None,
            None,
        ),
    ],
)
def test_model_of_the_environment_or_the_settings_sets_the_budget(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    data: dict,
    environment: str | None,
    limit: int | None,
) -> None:
    many_skills(tmp_path, 40)
    settings(tmp_path, data)
    if environment is not None:
        monkeypatch.setenv("ANTHROPIC_MODEL", environment)

    expected = [] if limit is None else [over(13660, limit)]
    assert titles(run(tmp_path)) == expected


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        (HIDDEN, []),
        ('disable-model-invocation: "true"\n', []),
        ("disable-model-invocation: 1\n", []),
        ("paths: src\n", []),
        ('paths: ["**/*.py"]\n', []),
        ("disable-model-invocation: false\n", [over(6668, 300)]),
        ("path: src\n", [over(6668, 300)]),
    ],
)
def test_small_budget_is_only_reported_when_a_skill_is_listed(
    tmp_path: Path, extra: str, expected: list[str]
) -> None:
    budget(tmp_path, 0.0001)
    many_skills(tmp_path, 2, extra=extra)

    assert titles(run(tmp_path)) == expected


@pytest.mark.parametrize(
    ("header", "size"),
    [
        pytest.param("description: One.", 6313, id="description-only"),
        pytest.param("description: One.\nwhen_to_use: Two.", 6320, id="when-to-use"),
        pytest.param('description: One.\nwhen_to_use: ""', 6313, id="empty-when"),
        pytest.param('description: "a  b"', 6313, id="repeated-spaces"),
        pytest.param(f"description: {'d' * 2000}", 7845, id="cut-description"),
        pytest.param(
            f"description: {'d' * 1000}\nwhen_to_use: {'w' * 1000}",
            7845,
            id="cut-joined-text",
        ),
    ],
)
def test_run_measures_the_listed_text_of_each_skill(
    tmp_path: Path, header: str, size: int
) -> None:
    budget(tmp_path, 0.0001)
    raw_skill(tmp_path, "demo", f"---\n{header}\n---\n")

    assert titles(run(tmp_path)) == [over(size, 300)]


def test_skill_overrides_and_character_budget_variable_are_not_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SLASH_COMMAND_TOOL_CHAR_BUDGET", "9000000")
    overrides = {"s000": "off", "s001": "off"}
    settings(
        tmp_path, {"skillListingBudgetFraction": 0.0001, "skillOverrides": overrides}
    )
    many_skills(tmp_path, 2)

    assert titles(run(tmp_path)) == [over(6668, 300)]


@pytest.mark.parametrize(
    ("skills", "fraction", "model", "size", "limit"),
    [
        ([("one", "x" * 20), ("two", "y" * 30)], 0.0001, None, 6366, 300),
        ([("demo", "")], 0.002, None, 6307, 6000),
        ([("demo", "a\nb\tc  d")], 0.00012345, None, 6317, 370),
        ([("tool:demo", "one")], 0.00012365, None, 6317, 371),
        ([("a", "one")], 0.001, "claude-opus-4-5", 6309, 800),
        ([("a", "one")], 0.001, "claude-opus-4-6[1m]", 6309, 4000),
        ([("a", "one")], 0.001, "claude-sonnet-4-5-20250929", 6309, 800),
        ([("a", "one")], 0.001, "claude-sonnet-4-6[1m]", 6309, 4000),
        ([("a", "one")], 0.0001236, None, 6309, 371),
        ([("a", "one")], 0.0001234, None, 6309, 370),
        ([("four", "x" * 1341), ("five", "x" * 1342)], 0.003, None, 9001, 9000),
    ],
)
def test_over_budget_is_one_medium_with_estimate_and_budget(
    skills: list[tuple[str, str]],
    fraction: float,
    model: str | None,
    size: int,
    limit: int,
) -> None:
    found = listing_budget(skills, fraction, model)

    assert brief(found) == [("MEDIUM", over(size, limit), BUDGET_FIX, "authoring")]
    assert [(f.file, f.line) for f in found] == [(None, None)]


@pytest.mark.parametrize(
    ("skills", "fraction"),
    [
        pytest.param([("four", "x" * 1341)] * 2, 0.003, id="equal-to-budget"),
        pytest.param([("four", "x" * 1340)] * 2, 0.003, id="under-budget"),
        pytest.param([], 0.0001, id="no-listed-skills"),
        pytest.param([("one", "x"), ("two", "y")], 1, id="integer-fraction"),
        pytest.param([("one", "x")], 2, id="other-integer-fraction"),
        pytest.param([("one", "x")], 1e308, id="huge-fraction"),
    ],
)
def test_within_budget_yields_nothing(
    skills: list[tuple[str, str]], fraction: float
) -> None:
    assert listing_budget(skills, fraction, None) == []


@pytest.mark.parametrize(("count", "size"), [(20, 6407), (30, 6457)])
def test_block_scalar_descriptions_over_the_settings_budget_are_one_medium(
    tmp_path: Path, count: int, size: int
) -> None:
    budget(tmp_path, 0.0001)
    block_skill(tmp_path, "one", count)
    block_skill(tmp_path, "two", count, HIDDEN)

    report = run(tmp_path)

    assert report["audit"] == "authoring"
    assert report["scanned"] == {"config_dir": str(tmp_path), "skills": 2}
    assert [
        (f["severity"], f["title"], f["fix"], f["audit"]) for f in report["findings"]
    ] == [("MEDIUM", over(size, 300), BUDGET_FIX, "authoring")]
    assert report["summary"] == {**dict.fromkeys(SEVERITIES, 0), "MEDIUM": 1}


def test_fraction_outside_the_global_settings_file_is_not_read(tmp_path: Path) -> None:
    settings(tmp_path, {"model": "x"})
    (tmp_path / "settings.local.json").write_text(
        '{"skillListingBudgetFraction": 0.0001}'
    )
    block_skill(tmp_path, "one", 20)
    block_skill(tmp_path, "two", 20)

    report = run(tmp_path)

    assert titles(report) == []
    assert report["summary"] == dict.fromkeys(SEVERITIES, 0)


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
    many_skills(tmp_path, 150)  # larger than the default budget

    report = run(tmp_path)

    assert titles(report) == [INVALID]
    assert report["findings"][0]["severity"] == "INFO"


@pytest.mark.parametrize("content", [b"{not json", b"\xff\xfe", b"[1]"])
def test_unreadable_settings_reports_only_the_unreadable_info(
    tmp_path: Path, content: bytes
) -> None:
    many_skills(tmp_path, 150)  # larger than the default budget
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

    # A skill with an unreadable header is left out of the listing size.
    medium, info = report["findings"]
    assert medium["severity"] == "MEDIUM"
    assert medium["title"] == over(6408, 300)
    assert (info["severity"], info["title"]) == (
        "INFO",
        unreadable(len(frontmatters)),
    )
    assert report["scanned"]["skills"] == len(frontmatters) + 1


@pytest.mark.parametrize(
    "field", ["when_to_use: 2 files changed", "disable-model-invocation: 2 files"]
)
def test_unreadable_listing_field_is_noted(tmp_path: Path, field: str) -> None:
    budget(tmp_path, 1)
    raw_skill(tmp_path, "odd", f"---\ndescription: short\n{field}\n---\n")

    assert titles(run(tmp_path)) == [unreadable(1)]


def test_unreadable_field_keeps_the_readable_text_in_the_size(tmp_path: Path) -> None:
    budget(tmp_path, 0.0001)
    front = f"---\ndescription: {words(30)}\nwhen_to_use: 2 files changed\n---\n"
    raw_skill(tmp_path, "odd", front)

    assert titles(run(tmp_path)) == [over(6457, 300), unreadable(1)]


def test_malformed_deny_rules_do_not_stop_the_budget_check(tmp_path: Path) -> None:
    deny = {"deny": None}
    settings(tmp_path, {"permissions": deny, "skillListingBudgetFraction": 0.0001})
    block_skill(tmp_path, "one", 20)

    found = titles(run(tmp_path))

    assert SETTINGS_NOTE in found
    assert any(title.startswith("the skill listing needs") for title in found)


@pytest.mark.parametrize(
    ("frontmatter", "size"),
    [
        ("no frontmatter at all\n", 6306),
        ("---\nname: x\n---\n", 6306),
        ("---\ndescription: true\n---\n", 6306),
        ("---\ndescription: 7\n---\n", 6306),
        (f"---\ndescription:\n  - {words(30)}\n---\n", 6306),
        ('---\nname: "a" b\ndescription: short text\n---\n', 6318),
    ],
)
def test_absent_or_non_text_description_is_ignored_not_unreadable(
    tmp_path: Path, frontmatter: str, size: int
) -> None:
    budget(tmp_path, 0.0001)
    raw_skill(tmp_path, "odd", frontmatter)

    assert titles(run(tmp_path)) == [over(size, 300)]


def plugin_skill(config: Path, body: str, version: str = "1.0.0") -> Path:
    plugin = config / "plugins" / "cache" / "market" / "tool" / version
    return make_skill(plugin / "skills", body, "helper")


@pytest.mark.parametrize(("plugin", "size"), [("tool", 6329), ("longer-tool", 6336)])
def test_plugin_skills_are_scanned_and_their_descriptions_counted(
    tmp_path: Path, plugin: str, size: int
) -> None:
    budget(tmp_path, 0.0001)
    cache = tmp_path / "plugins" / "cache" / "market"
    make_skill(cache / plugin / "1.0.0" / "skills", "", "helper")
    install(tmp_path, {f"{plugin}@market": "1.0.0"})

    report = run(tmp_path)

    assert report["scanned"]["skills"] == 1
    assert titles(report) == [over(size, 300)]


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


def test_missing_config_dir_reports_nothing(tmp_path: Path) -> None:
    report = run(tmp_path / "absent")

    assert report["scanned"] == {"config_dir": str(tmp_path / "absent"), "skills": 0}
    assert titles(report) == []


def test_run_reports_every_check_sorted_by_severity(tmp_path: Path) -> None:
    deny = {"deny": ["Bash(curl:*)"]}
    settings(tmp_path, {"permissions": deny, "skillListingBudgetFraction": 0})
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
        ("INFO", INVALID, None),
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
    assert len(own) == 1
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
