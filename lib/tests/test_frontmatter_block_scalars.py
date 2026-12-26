"""Tests for typed reading of frontmatter block scalars."""

import pytest
from frontmatter import DOCUMENT, typed_fields
from test_frontmatter import _assert_typed, _doc


@pytest.mark.parametrize("marker", [">2", "|2-", ">2 # note", "> text", '|"open'])
def test_typed_consumes_the_body_of_an_unreadable_block_marker(marker):
    lines = [f"first: {marker}", "  it's [open", "", '    "x', "  # note", "  key: a: b"]
    _assert_typed(_doc("before: 1", *lines, "last: end"), {"before": 1, "last": "end"}, ["first"])
    assert typed_fields(_doc("before: 1", *lines, "...")) == ({}, [DOCUMENT])


@pytest.mark.parametrize(
    "lines, expected",
    [
        pytest.param(["|", "  a", "  b"], "a\nb\n", id="literal-clip"),
        pytest.param(["|-", "  a", "  b"], "a\nb", id="literal-strip"),
        pytest.param(["|+", "  a", "  b"], "a\nb\n", id="literal-keep"),
        pytest.param([">", "  a", "  b", "  c"], "a b c\n", id="folded-clip"),
        pytest.param([">-", "  a", "  b", "  c"], "a b c", id="folded-strip"),
        pytest.param([">+", "  a", "  b", "  c"], "a b c\n", id="folded-keep"),
        pytest.param(["|", "  a", "", ""], "a\n", id="literal-clip-drops-trailing-blanks"),
        pytest.param(["|-", "  a", "", ""], "a", id="literal-strip-drops-trailing-blanks"),
        pytest.param(["|+", "  a", "", ""], "a\n\n\n", id="literal-keep-keeps-trailing-blanks"),
        pytest.param([">", "  a", ""], "a\n", id="folded-clip-drops-trailing-blank"),
        pytest.param([">-", "  a", ""], "a", id="folded-strip-drops-trailing-blank"),
        pytest.param([">+", "  a", ""], "a\n\n", id="folded-keep-one-trailing-blank"),
        pytest.param([">+", "  a", "", ""], "a\n\n\n", id="folded-keep-two-trailing-blanks"),
        pytest.param(["|", "", "  a", "", "", "  b"], "\na\n\n\nb\n", id="literal-inner-blanks"),
        pytest.param([">", "", "  a"], "\na\n", id="folded-one-leading-blank"),
        pytest.param([">", "", "", "  a"], "\n\na\n", id="folded-two-leading-blanks"),
        pytest.param([">", "  a", "", "  b"], "a\nb\n", id="folded-one-inner-blank"),
        pytest.param([">", "  a", "", "", "  b"], "a\n\nb\n", id="folded-two-inner-blanks"),
        pytest.param([">", "  a", "", "", "", "  b"], "a\n\n\nb\n", id="folded-three-inner-blanks"),
        pytest.param(["|", "    a", "      b", "    c"], "a\n  b\nc\n", id="literal-keeps-extra-indent"),
        pytest.param(["|", " a  ", "  ", " b"], None, id="blank-longer-than-base"),
        pytest.param(["|", "  a  ", " ", "  b"], "a  \n\nb\n", id="literal-trailing-spaces-and-short-blank"),
        pytest.param(["|-", "  a  "], "a  ", id="literal-strip-keeps-last-trailing-spaces"),
        pytest.param(["|", "  a  "], "a  \n", id="literal-clip-keeps-last-trailing-spaces"),
        pytest.param([">-", "  a  "], "a  ", id="folded-strip-keeps-last-trailing-spaces"),
        pytest.param(["|", "  # x", "  k: 'v", "  - yes"], "# x\nk: 'v\n- yes\n", id="content-is-not-parsed"),
        pytest.param([">-", "  12"], "12", id="digits-stay-text"),
        pytest.param(["| # note", "  a"], "a\n", id="literal-marker-comment"),
        pytest.param([">-  # note", "  a", "  b"], "a b", id="folded-marker-comment"),
        pytest.param([">", "  a  ", "  b"], "a   b\n", id="folded-trailing-spaces-kept"),
        pytest.param(["|", "  a", "# note"], "a\n", id="literal-ends-at-column-zero-comment"),
        pytest.param([">", "  a", "  b", "# note"], "a b\n", id="folded-ends-at-column-zero-comment"),
        pytest.param(["|"], "", id="literal-without-body"),
        pytest.param([">-"], "", id="folded-without-body"),
        pytest.param(["|+"], "", id="keep-without-body"),
        pytest.param(["|", "", ""], "", id="literal-clip-blank-body"),
        pytest.param([">-", ""], "", id="folded-strip-blank-body"),
        pytest.param(["|+", ""], None, id="literal-keep-blank-body"),
        pytest.param([">+", "", ""], None, id="folded-keep-blank-body"),
        pytest.param([">", "  a", "    b", "  c"], None, id="folded-extra-indent"),
        pytest.param([">", "  a", "    ", "  b"], None, id="folded-blank-longer-than-base"),
    ],
)
def test_typed_reads_block_scalars_before_another_key(lines, expected):
    """An expected value of None means that the key is too complex."""
    text = _doc(f"first: {lines[0]}", *lines[1:], "last: end")
    if expected is None:
        _assert_typed(text, {"last": "end"}, ["first"])
    else:
        _assert_typed(text, {"first": expected, "last": "end"}, [])


@pytest.mark.parametrize(
    "lines, expected",
    [
        pytest.param(["|", "  a", "  b"], "a\nb", id="literal-clip"),
        pytest.param(["|+", "  a", "  b"], "a\nb", id="literal-keep"),
        pytest.param([">", "  a", "  b"], "a b", id="folded-clip"),
        pytest.param([">-", "  a", "  b"], "a b", id="folded-strip"),
        pytest.param(["|", "  a", ""], "a\n", id="literal-clip-then-blank"),
        pytest.param(["|", "  a", "# note"], "a\n", id="literal-clip-then-comment"),
        pytest.param([">", "  a", "# note"], "a\n", id="folded-clip-then-comment"),
        pytest.param(["|+", "  a", "", ""], "a\n\n", id="literal-keep-then-blanks"),
        pytest.param([">"], "", id="folded-without-body"),
    ],
)
def test_typed_adds_no_newline_after_the_last_frontmatter_line(lines, expected):
    _assert_typed(_doc(f"first: {lines[0]}", *lines[1:]), {"first": expected}, [])


@pytest.mark.parametrize("marker", ["|", "|-", "|+", ">", ">-", ">+"])
def test_typed_lists_the_key_of_a_block_scalar_with_a_line_left_of_the_base_indent(marker):
    text = _doc("name: alpha", f"first: {marker}", "    a", "  b", "last: end")
    _assert_typed(text, {"name": "alpha", "last": "end"}, ["first"])
