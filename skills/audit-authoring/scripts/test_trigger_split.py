"""Pins how the descriptions of audit-claude-config and audit-config split their triggers."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_ROOT / "lib"))

from frontmatter import typed_fields

ORCHESTRATOR = _ROOT / "skills" / "audit-claude-config" / "SKILL.md"
CONFIG = _ROOT / "skills" / "audit-config" / "SKILL.md"
PREFIX = "Use when running EVERY audit at once"
LIMIT = 250

NO_PREFIX = f"orchestrator description does not start with {PREFIX!r}"
NO_HANDOFF = "orchestrator description does not mention audit-config"


def _violations(orchestrator_md: Path, config_md: Path) -> list[str]:
    violations = []
    for name, path in (("orchestrator", orchestrator_md), ("config", config_md)):
        fields, _ = typed_fields(path.read_text(encoding="utf-8"))
        description = (fields or {}).get("description")
        if not isinstance(description, str):
            violations.append(f"{name} description is missing or not a string")
            continue
        description = description.strip()
        if name == "orchestrator":
            if not description.startswith(PREFIX):
                violations.append(NO_PREFIX)
            if "audit-config" not in description:
                violations.append(NO_HANDOFF)
        if len(description) > LIMIT:
            violations.append(f"{name} description is longer than {LIMIT}")
    return violations


def _mutated(tmp_path: Path, source: Path, old: str, new: str) -> Path:
    text = source.read_text(encoding="utf-8")
    assert old in text
    copy = tmp_path / "SKILL.md"
    copy.write_text(text.replace(old, new, 1), encoding="utf-8")
    return copy


def test_shipped_descriptions_split_the_triggers() -> None:
    assert _violations(ORCHESTRATOR, CONFIG) == []


@pytest.mark.parametrize(
    ("old", "new", "violation"),
    [
        ("EVERY audit", "every check", NO_PREFIX),
        ("use audit-config", "use another skill", NO_HANDOFF),
        ('"audit claude config".', '"audit claude config". ' + "x" * LIMIT, "orchestrator description is longer than 250"),
        ("description:", "summary:", "orchestrator description is missing or not a string"),
        ("description: Use", "description: true\nsummary: Use", "orchestrator description is missing or not a string"),
    ],
)
def test_broken_orchestrator_description_is_reported(tmp_path: Path, old: str, new: str, violation: str) -> None:
    copy = _mutated(tmp_path, ORCHESTRATOR, old, new)

    assert _violations(copy, CONFIG) == [violation]


@pytest.mark.parametrize(
    ("old", "new", "violation"),
    [
        ('"audit settings".', '"audit settings". ' + "x" * LIMIT, "config description is longer than 250"),
        ("description:", "summary:", "config description is missing or not a string"),
        ("description: >-", "description: true\nsummary: >-", "config description is missing or not a string"),
    ],
)
def test_broken_config_description_is_reported(tmp_path: Path, old: str, new: str, violation: str) -> None:
    copy = _mutated(tmp_path, CONFIG, old, new)

    assert _violations(ORCHESTRATOR, copy) == [violation]
