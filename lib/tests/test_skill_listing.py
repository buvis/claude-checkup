"""Tests for the text and the size of the skill listing of the client."""

import pytest
from frontmatter import typed_fields
from skill_listing import listed_text, listing_size

LIMIT = 1536


def _text_of(*lines):
    return listed_text(*typed_fields("\n".join(["---", *lines, "---", "body\n"])))


@pytest.mark.parametrize(
    "header",
    [
        "disable-model-invocation: true",
        "disable-model-invocation: TRUE",
        "disable-model-invocation: tRuE",
        'disable-model-invocation: "true"',
        "disable-model-invocation: yes",
        "disable-model-invocation: 'YES'",
        "disable-model-invocation: on",
        "disable-model-invocation: oN",
        "disable-model-invocation: 1",
        'disable-model-invocation: "1"',
        "paths: src",
        "paths:",
        "paths:\n  - src\n  - lib",
        'paths: ["**/*.py"]',  # typed_fields lists this key as too complex
    ],
)
def test_hidden_skill_has_no_listed_text(header):
    assert _text_of("description: Does a thing.", header) is None
    assert _text_of(header, "when_to_use: Often.") is None


@pytest.mark.parametrize(
    "header",
    [
        "disable-model-invocation: false",
        "disable-model-invocation: No",
        "disable-model-invocation: off",
        "disable-model-invocation: 0",
        "disable-model-invocation: 10",
        "disable-model-invocation:",
        'disable-model-invocation: "false"',
        "disable-model-invocation: truest",
        "disable-model: true",
        "user-invocable: true",
        "path: src",
        "paths-ignore: src",
        'globs: ["**/*.py"]',
    ],
)
@pytest.mark.parametrize("description", ["Does a thing.", "Finds dead links"])
def test_skill_without_a_true_hiding_key_is_listed(header, description):
    assert _text_of(f"description: {description}", header) == description


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        pytest.param(["description: One.", "when_to_use: Two."], "One. - Two.", id="both"),
        pytest.param(["when_to_use: Late", "description: Early"], "Early - Late", id="reversed"),
        pytest.param(["description: One.", "when_to_use: 7"], "One.", id="when-is-a-number"),
        pytest.param(["description: One.", "when_to_use:"], "One.", id="when-is-empty"),
        pytest.param(["description: One.", 'when_to_use: ""'], "One.", id="when-is-empty-text"),
        pytest.param(["description: One.", "when-to-use: Two."], "One.", id="other-key"),
        pytest.param(["description: " + "a" * LIMIT], "a" * LIMIT, id="at-the-limit"),
        pytest.param(["description: " + "a" * LIMIT + "b"], "a" * LIMIT, id="one-over"),
        pytest.param(["description: " + "é" * (LIMIT + 1)], "é" * LIMIT, id="characters-not-bytes"),
        pytest.param(
            ["description: " + "a" * 1000, "when_to_use: " + "b" * 533],
            "a" * 1000 + " - " + "b" * 533,
            id="joined-at-the-limit",
        ),
        pytest.param(
            ["description: " + "a" * 1000, "when_to_use: " + "b" * 534],
            "a" * 1000 + " - " + "b" * 533,
            id="joined-one-over",
        ),
    ],
)
def test_when_to_use_is_part_of_the_text_and_the_text_is_cut(lines, expected):
    assert _text_of(*lines) == expected


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        pytest.param(["description: |-", "  a", "  b"], "a\nb", id="line-break"),
        pytest.param(["description: |-", "  a", "", "  b"], "a\n\nb", id="blank-line"),
        pytest.param(['description: "a  b"'], "a  b", id="repeated-spaces"),
        pytest.param(
            ['description: "a  b"', "when_to_use: |-", "  c", "  d"],
            "a  b - c\nd",
            id="both-fields",
        ),
    ],
)
def test_listed_text_keeps_line_breaks_and_repeated_spaces(lines, expected):
    assert _text_of(*lines) == expected


@pytest.mark.parametrize(
    "lines",
    [
        [],
        ["name: demo"],
        ["when_to_use: Often."],
        ["description:"],
        ["description: true", "when_to_use: Often."],
        ["description: 7"],
    ],
)
def test_listed_skill_without_a_description_has_an_empty_text(lines):
    assert _text_of(*lines) == ""


@pytest.mark.parametrize(
    ("skills", "size"),
    [
        pytest.param([], 6300, id="built-in-skills-only"),
        pytest.param([("demo", "")], 6307, id="name-without-text"),
        pytest.param([("demo", "x")], 6310, id="name-with-text"),
        pytest.param([("tool:helper", "Does a thing.")], 6329, id="plugin-name"),
        pytest.param([("a", "é" * 10), ("bcd", ""), ("ef", "xyz")], 6332, id="mixed"),
        pytest.param([(f"s{n:03}", "d" * 175) for n in range(40)], 13660, id="many"),
        pytest.param([("same", "text"), ("same", "text")], 6326, id="equal-pairs"),
    ],
)
def test_listing_size_adds_each_name_and_text_to_the_built_in_skills(skills, size):
    assert listing_size(skills) == size
