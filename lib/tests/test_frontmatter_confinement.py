"""Tests that an open frontmatter value affects only its own key."""

import pytest
from frontmatter import DOCUMENT, typed_fields
from test_frontmatter import _assert_typed, _doc


@pytest.mark.parametrize(
    "lines, too_complex",
    [
        pytest.param(["metadata:", '  k: "open'], ["metadata"], id="nested-map"),
        pytest.param(["first: [x,", "  y"], ["first"], id="multi-line-flow-sequence"),
    ],
)
def test_typed_lists_only_the_last_key_when_its_value_is_open(lines, too_complex):
    _assert_typed(_doc("name: a", *lines), {"name": "a"}, too_complex)


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param(['first: "open', ""], id="blank-line-after-quote"),
        pytest.param(["first: [x", "# note"], id="comment-after-flow-sequence"),
        pytest.param(['first: "Use when: x'], id="colon-space-in-open-quote"),
        pytest.param(['first: "one', '  two: three"'], id="colon-space-in-wrapped-quote"),
    ],
)
def test_typed_reads_the_key_after_an_unreadable_value(lines):
    _assert_typed(_doc("name: a", *lines, "last: end"), {"name": "a", "last": "end"}, ["first"])


def test_typed_keeps_an_open_key_listed_when_a_later_repeat_is_readable():
    _assert_typed(_doc('z: "open', "z: b"), {}, ["z"])


def test_typed_reads_every_value_type_after_an_open_value():
    text = _doc('first: "open', "flag: true", "n: 5", "e:", "tags:", "  - a")
    _assert_typed(text, {"flag": True, "n": 5, "e": None, "tags": ["a"]}, ["first"])


def test_typed_rejects_the_document_for_an_unreadable_key_after_an_open_value():
    assert typed_fields(_doc("name: a", 'first: "open', '"k": x', "last: end")) == ({}, [DOCUMENT])


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("name:x: y", id="colon-space-after-inner-colon"),
        pytest.param("just http://x:", id="final-colon-after-url"),
        pytest.param("name:x: # note", id="final-colon-before-comment"),
        pytest.param("name:x#y: z", id="colon-space-after-hash-without-space"),
        pytest.param("name : x", id="space-before-colon"),
        pytest.param("? name:x", id="explicit-key"),
        pytest.param("/usr/bin: x", id="slash-key"),
        pytest.param("$HOME: x", id="dollar-key"),
        pytest.param("(note): x", id="parenthesis-key"),
    ],
)
def test_typed_rejects_the_document_for_a_colon_line_that_can_still_be_a_key(line):
    for earlier in ([], ["name: a", "tags: [a]"], ["name: a", 'first: "open']):
        assert typed_fields(_doc(*earlier, line, "last: end")) == ({}, [DOCUMENT])


@pytest.mark.parametrize("line", ["just text", "9 lives", "name:x", "just http://x"])
def test_typed_returns_none_for_a_stray_first_line_before_a_key(line):
    assert typed_fields(_doc(line, "last: end")) == (None, [])


def test_typed_returns_none_for_an_invalid_plain_value_after_an_open_value():
    assert typed_fields(_doc("name: a", 'first: "open', "model: b: c", "last: end")) == (None, [])
