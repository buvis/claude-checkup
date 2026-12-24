"""Tests for frontmatter field extraction from markdown files."""

from pathlib import Path

import pytest
from frontmatter import fields

SKILLS_DIR = Path(__file__).resolve().parents[2] / "skills"


def _doc(*lines: str) -> str:
    """Wrap lines in a closed frontmatter fence, followed by a body."""
    return "\n".join(["---", *lines, "---", "", "body: not frontmatter", ""])


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty-input"),
        pytest.param("# Title\n\nname: alpha\n", id="no-frontmatter"),
        pytest.param("---\nname: alpha\ndescription: beta\n", id="unclosed-fence"),
        pytest.param("\n---\nname: alpha\n---\n", id="fence-after-blank-line"),
        pytest.param("intro\n---\nname: alpha\n---\n", id="fence-after-text"),
        pytest.param("----\nname: alpha\n---\n", id="four-dash-opening"),
        pytest.param("---\nname: alpha\n  ---\n", id="indented-closing-fence"),
    ],
)
def test_returns_empty_dict_without_a_closed_leading_fence(text):
    assert fields(text) == {}


@pytest.mark.parametrize(
    "lines, expected",
    [
        pytest.param(["name: alpha", "model: opus"], {"name": "alpha", "model": "opus"}, id="several-keys"),
        pytest.param(["name:   gamma   "], {"name": "gamma"}, id="value-is-stripped"),
        pytest.param(["url: http://x:80/y"], {"url": "http://x:80/y"}, id="splits-at-first-colon"),
        pytest.param(["name:", "model: opus"], {"name": "", "model": "opus"}, id="empty-value"),
        pytest.param(["just text", "name: alpha"], {"name": "alpha"}, id="line-without-colon-ignored"),
        pytest.param(
            ["metadata:", "  name: nested", "\tmodel: tabbed", " tools: one-space", "name: top"],
            {"metadata": "", "name": "top"},
            id="indented-lines-are-not-keys",
        ),
        pytest.param(["name: first", "name: second"], {"name": "first"}, id="first-key-wins"),
        pytest.param(["name:", "name: second"], {"name": ""}, id="first-key-wins-when-empty"),
        pytest.param(
            ["name: alpha", "name-long: beta"],
            {"name": "alpha", "name-long": "beta"},
            id="shared-prefix-keys-stay-distinct",
        ),
    ],
)
def test_reads_top_level_key_lines(lines, expected):
    assert fields(_doc(*lines)) == expected


def test_ignores_key_lines_after_the_first_closing_fence():
    text = "---\nname: alpha\n---\nmodel: opus\n---\n"
    assert fields(text) == {"name": "alpha"}


@pytest.mark.parametrize(
    "raw, expected",
    [
        pytest.param('"alpha beta"', "alpha beta", id="double-quoted"),
        pytest.param("'gamma: delta'", "gamma: delta", id="single-quoted"),
        pytest.param('""nested""', '"nested"', id="only-one-pair-stripped"),
        pytest.param("\"'mixed'\"", "'mixed'", id="only-outer-pair-stripped"),
        pytest.param("\"mismatched'", "\"mismatched'", id="mismatched-quotes-kept"),
        pytest.param('"leading only', '"leading only', id="leading-quote-kept"),
        pytest.param('trailing only"', 'trailing only"', id="trailing-quote-kept"),
        pytest.param('say "hi" now', 'say "hi" now', id="inner-quotes-kept"),
    ],
)
def test_strips_one_pair_of_matching_surrounding_quotes(raw, expected):
    assert fields(_doc(f"description: {raw}")) == {"description": expected}


@pytest.mark.parametrize("marker", [">-", ">", "|", "|-"])
def test_joins_block_scalar_lines_until_a_nested_key_block(marker):
    text = _doc(
        f"description: {marker}",
        "  first line",
        "    second: indented more  ",
        "\tthird line",
        "metadata:",
        "  name: nested",
        "model: opus",
    )
    assert fields(text) == {
        "description": "first line second: indented more third line",
        "metadata": "",
        "model": "opus",
    }


@pytest.mark.parametrize(
    "stopper",
    [
        pytest.param("", id="blank-line"),
        pytest.param(" one space", id="one-space-indent"),
        pytest.param("unindented", id="unindented-line"),
    ],
)
def test_block_scalar_stops_at_first_line_without_indent(stopper):
    text = _doc("description: >-", "  kept", stopper, "  dropped")
    assert fields(text) == {"description": "kept"}


def test_block_scalar_without_indented_lines_is_empty():
    text = _doc("description: |", "name: alpha")
    assert fields(text) == {"description": "", "name": "alpha"}


def test_value_merely_starting_with_block_marker_is_literal():
    text = _doc("description: > quoted reply", "  continuation")
    assert fields(text) == {"description": "> quoted reply"}


def _skill_fields(directory: str) -> dict:
    return fields((SKILLS_DIR / directory / "SKILL.md").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "directory, description",
    [
        (
            "audit-config",
            "Use when auditing Claude settings.json: loose permissions, hardcoded secrets, "
            "hook health/injection, risky MCP servers, cross-level conflicts. Triggers on "
            '"audit config", "audit security", "audit permissions", "audit hooks", "audit settings".',
        ),
        (
            "audit-context",
            "Use when auditing token overhead or context budget. Estimates per-component tokens, "
            "classifies as always-loaded/on-demand/hidden tax. Triggers on "
            '"audit context", "check token usage", "context budget", '
            '"how much context am I using", "token overhead".',
        ),
    ],
)
def test_reads_pinned_name_and_description_from_repo_skills(directory, description):
    result = _skill_fields(directory)
    assert result["name"] == directory
    assert result["description"] == description


def test_every_repo_skill_has_directory_name_and_clean_description():
    directories = sorted(path.parent.name for path in SKILLS_DIR.glob("*/SKILL.md"))
    assert {"audit-authoring", "audit-sessions", "audit-mcp-health"} <= set(directories)
    for directory in directories:
        result = _skill_fields(directory)
        assert result["name"] == directory
        assert result["description"], directory
        assert not result["description"].startswith(('"', "'", ">", "|")), directory
