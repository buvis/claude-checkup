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


@pytest.mark.parametrize(
    "raw, expected",
    [
        pytest.param('"first\tsecond"', "first\tsecond", id="double-quoted"),
        pytest.param("'third\tfourth'", "third\tfourth", id="single-quoted"),
        pytest.param('"\ta\t\tb\t"', "\ta\t\tb\t", id="several-tabs-in-double-quotes"),
        pytest.param("'\t'", "\t", id="only-a-tab-in-single-quotes"),
        pytest.param("'it''s\tb'", "it's\tb", id="after-a-doubled-single-quote"),
        pytest.param('"it\'s #\tb: c"', "it's #\tb: c", id="after-punctuation-in-double-quotes"),
        pytest.param('"a\tb" # note', "a\tb", id="before-a-tab-free-comment"),
        pytest.param('"a\tb" # say "x"', "a\tb", id="before-double-quotes-in-a-comment"),
        pytest.param("'c\td' # it's 'x'", "c\td", id="before-single-quotes-in-a-comment"),
    ],
)
def test_typed_reads_a_tab_in_a_one_line_quoted_value_as_content(raw, expected):
    _assert_typed(_doc(f"description: {raw}", "context: thread"), {"description": expected, "context": "thread"}, [])


@pytest.mark.parametrize(
    "lines, tab_free",
    [
        pytest.param(["first: a\tb"], "a b", id="plain-value"),
        pytest.param(['first: say "a\tb"'], 'say "a b"', id="quotes-inside-a-plain-value"),
        pytest.param(["first:\tvalue"], "value", id="between-colon-and-plain-value"),
        pytest.param(['first:\t"value"'], "value", id="between-colon-and-quoted-value"),
        pytest.param(["first: \tvalue"], "value", id="after-colon-and-space"),
        pytest.param(["first: a\t"], "a", id="after-a-plain-value"),
        pytest.param(["first: 5\t"], 5, id="after-an-integer"),
        pytest.param(["first: true\t"], True, id="after-a-boolean"),
        pytest.param(["first:\t", "- a"], ["a"], id="key-line-above-a-column-zero-list"),
        pytest.param(['first: "a"\t'], "a", id="after-a-double-quoted-value"),
        pytest.param(["first: 'a'\t# note"], "a", id="between-single-quoted-value-and-comment"),
        pytest.param(["first: a # no\tte"], "a", id="comment-after-a-plain-value"),
        pytest.param(["first: 'a' # it's 'no\tte'"], "a", id="quotes-in-a-comment"),
        pytest.param(['first: "a b" # no\tte'], "a b", id="comment-after-a-quoted-value"),
        pytest.param(["first: # no\tte"], None, id="comment-after-an-empty-value"),
        pytest.param(["first: a", "  # no\tte"], "a", id="indented-comment-below"),
        pytest.param(['first: "a"', "", "  # no\tte"], "a", id="indented-comment-below-a-blank-line"),
        pytest.param(["first: |", "  a\tb", "  c"], "a b\nc\n", id="literal-block-scalar"),
        pytest.param(["first: >-", "  a", '  "b\tc"'], 'a "b c"', id="folded-block-scalar"),
        pytest.param(["first: | # no\tte", "  a"], "a\n", id="block-marker-comment"),
        pytest.param(["first:", "  - a", "  - b\tc"], ["a", "b c"], id="nested-list"),
    ],
)
def test_typed_lists_only_the_key_with_a_tab_outside_quotes(lines, tab_free):
    spaced = [line.replace("\t", " ") for line in lines]
    _assert_typed(_doc("before: 1", *spaced, "last: end"), {"before": 1, "first": tab_free, "last": "end"}, [])
    _assert_typed(_doc("before: 1", *lines, "last: end"), {"before": 1, "last": "end"}, ["first"])


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param(['first: "a\tb"\t# note'], id="inside-and-after-quotes"),
        pytest.param(['first: "a\tb" # no\tte'], id="inside-quotes-and-in-comment"),
        pytest.param(['first: "a\tb"', "  # no\tte"], id="inside-quotes-and-in-indented-comment"),
        pytest.param(["first:", "  k: a\tb"], id="nested-map"),
        pytest.param(["first:", "  k: 'a\tb'"], id="quotes-in-a-nested-map"),
        pytest.param(['first: "one\ttwo', '  three"'], id="first-line-of-a-multi-line-quote"),
        pytest.param(["first: 'one", "  two\tthree'"], id="last-line-of-a-multi-line-quote"),
        pytest.param(['first: ["a\tb"]'], id="quotes-in-a-flow-sequence"),
        pytest.param(['first: "a\tb'], id="open-quote"),
        pytest.param(['first: "a\tb" c "d"'], id="text-between-two-quoted-parts"),
        pytest.param(["first: 'a\tb'c'"], id="undoubled-single-quote"),
        pytest.param(['first: "a\tb\\n"'], id="backslash-escape-after-the-tab"),
        pytest.param(['first: "a\tb"', "  c"], id="tab-free-line-below"),
    ],
)
def test_typed_lists_only_the_key_when_quotes_around_a_tab_do_not_make_it_readable(lines):
    _assert_typed(_doc("before: 1", *lines, "last: end"), {"before": 1, "last": "end"}, ["first"])


def test_typed_lists_every_key_with_an_unreadable_tab_in_file_order():
    text = _doc("z: a\tb", 'm: "c\td"', "y: |", "  e\tf", "n: 'g\th'", "a:\ti")
    _assert_typed(text, {"m": "c\td", "n": "g\th"}, ["z", "y", "a"])


def test_typed_keeps_a_key_with_a_tab_listed_when_a_repeat_is_readable():
    for lines in (["z: a\tb", "z: b"], ["z: b", "z: a\tb"]):
        _assert_typed(_doc(*lines), {}, ["z"])


def test_typed_lists_the_only_key_when_a_tab_separates_it_from_its_value():
    assert typed_fields(_doc("name:\tvalue")) == ({}, ["name"])
    assert typed_fields(_doc("name:value")) == (None, [])


@pytest.mark.parametrize("comment", ["# no\tte", "#\tname: x", "# it's \"open\t"])
def test_typed_skips_a_column_zero_comment_with_a_tab(comment):
    text = _doc(comment, "name: a", comment, "tags:", "  - b", comment, "  - c", "body: |", "  d", comment, "last: end")
    _assert_typed(text, {"name": "a", "tags": ["b", "c"], "body": "d\n", "last": "end"}, [])


@pytest.mark.parametrize(
    "line",
    [
        pytest.param('\t"k": x', id="leading-tab"),
        pytest.param('"k": x\ty', id="quoted-key"),
        pytest.param("? k\tx", id="explicit-key"),
        pytest.param("k : x\ty", id="space-before-colon"),
        pytest.param("9k: x\ty", id="digit-key"),
        pytest.param("{k: x\ty}", id="flow-mapping"),
    ],
)
def test_typed_rejects_the_document_for_a_tab_in_a_line_outside_the_grammar(line):
    for earlier in ([], ["name: a"], ['name: "a\tb"'], ["name: a\tb"]):
        assert typed_fields(_doc(*earlier, line, "last: end")) == ({}, [DOCUMENT])


def test_typed_reports_a_line_that_starts_with_a_tab_and_reads_no_key_from_it():
    for earlier in ([], ["first: x"]):
        values, too_complex = typed_fields(_doc(*earlier, "\tname: a", "last: end"))
        assert "name" not in (values or {})
        assert values is None or too_complex


@pytest.mark.parametrize("char", ["\r", "\x00", "\x0b", "\x1b", "\x7f", "\x85", "\u2028", "\uffff"], ids=ascii)
@pytest.mark.parametrize(
    "template",
    [
        pytest.param('name: "a\t{}b"', id="after-a-tab-in-double-quotes"),
        pytest.param("name: 'a{}\tb'", id="before-a-tab-in-single-quotes"),
        pytest.param("name: a\t{}b", id="plain-value"),
        pytest.param("# no\t{}te", id="column-zero-comment"),
        pytest.param("name: |\n  a\t{}b", id="block-scalar"),
        pytest.param("name: a\tb\nmodel: c{}d", id="next-key"),
    ],
)
def test_typed_rejects_the_document_for_another_control_character_near_a_tab(template, char):
    assert typed_fields(_doc("first: x", template.format(char), "last: y")) == ({}, [DOCUMENT])


def test_typed_rejects_the_document_for_a_tab_after_the_closing_fence():
    for value in ('"a\tb"', "a\tb"):
        assert typed_fields(f"---\nname: {value}\n---\t\nbody\n") == ({}, [DOCUMENT])


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param(["first: [", "  Read", "]"], id="bracket"),
        pytest.param(["first: {", "  a: 1", "}"], id="brace"),
        pytest.param(['first: "', "  text", '"'], id="double-quote"),
        pytest.param(["first: '", "  text", "'"], id="single-quote"),
        pytest.param(["first:", "  [", "  Read", "]"], id="value-opened-below-the-key"),
        pytest.param(["first: [", "]"], id="nothing-between"),
        pytest.param(["first: [", "  [a", "]]"], id="two-closers"),
        pytest.param(["first: [", "  Read", "],"], id="comma"),
        pytest.param(["first: [", "  Read", "] # note"], id="comment"),
        pytest.param(["first: {", "  a: 1", "}, # see: this"], id="comma-and-comment-with-colon"),
        pytest.param(["first: [", "  Read", "]\t# note"], id="tab-before-comment"),
        pytest.param(["first: [", "  Read", "]\t"], id="trailing-tab"),
        pytest.param(["first: {", "  a: [", "    1", "]", "}"], id="nested-flow-in-a-map"),
        pytest.param(["first: [", "  [", "]", "]"], id="nested-flow-sequence"),
        pytest.param(["first: {", "  a: [", "    1", "]}"], id="two-kinds-on-one-line"),
        pytest.param(["first: {", "  a: [", "    1", "] }"], id="space-between-closers"),
        pytest.param(["first: [", "  [", "    1", "], ]"], id="comma-between-closers"),
        pytest.param(["first: {", "  a: [", "    1", "]", "  , b: 2", "# note", "}"], id="lines-between-closers"),
    ],
)
def test_typed_lists_the_key_closed_at_column_zero_and_reads_on(lines):
    _assert_typed(_doc("name: a", *lines, "context: thread"), {"name": "a", "context": "thread"}, ["first"])
    _assert_typed(_doc(*lines), {}, ["first"])


def test_typed_lists_every_key_closed_at_column_zero_in_file_order():
    text = _doc("z: [", "  Read", "]", "name: b", "a: {", "  k: 1", "}", "last: end")
    _assert_typed(text, {"name": "b", "last": "end"}, ["z", "a"])


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param(["]"], id="no-key-above"),
        pytest.param(["name: demo", "]"], id="after-a-plain-value"),
        pytest.param(['name: "demo"', '"'], id="after-a-quoted-value"),
        pytest.param(["tags:", "  - a", "}"], id="after-a-list"),
        pytest.param(['first: "open', "name: demo", "]"], id="after-a-clean-key-below-an-open-one"),
        pytest.param(["first: [", "  Read", "] x"], id="closer-followed-by-text"),
        pytest.param(["first: [", "  Read", "]: x"], id="closer-used-as-a-key"),
    ],
)
def test_typed_rejects_the_document_for_a_column_zero_closer_outside_the_rule(lines):
    assert typed_fields(_doc(*lines, "context: thread")) == ({}, [DOCUMENT])


@pytest.mark.parametrize("line", ["\t", "\t\t", "\t# note", "\t# see: this"])
def test_typed_lists_only_the_key_above_a_tab_line(line):
    _assert_typed(_doc("name: demo", line, "context: thread"), {"context": "thread"}, ["name"])
    _assert_typed(_doc("before: 1", "model: opus", line), {"before": 1}, ["model"])


@pytest.mark.parametrize("line", ["\t", "\t# note"])
def test_typed_skips_a_tab_line_before_the_first_key(line):
    _assert_typed(_doc(line, line, "name: demo", "context: thread"), {"name": "demo", "context": "thread"}, [])


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param(["first: |", "  a", "\t", "  b"], id="inside-a-block-scalar"),
        pytest.param(["first:", "  - a", "\t# note", "  - b"], id="inside-an-indented-list"),
        pytest.param(["first:", "- a", "\t", "- b"], id="inside-a-column-zero-list"),
        pytest.param(['first: "open', "\t"], id="below-an-open-quote"),
    ],
)
def test_typed_gives_a_tab_line_to_the_key_above_it(lines):
    _assert_typed(_doc("before: 1", *lines, "last: end"), {"before": 1, "last": "end"}, ["first"])


def test_typed_rejects_the_document_for_a_tab_indented_key_line():
    assert typed_fields(_doc("name: demo", "\tname: a", "context: thread")) == ({}, [DOCUMENT])


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("./guide:en", id="dot-slash"),
        pytest.param(".env files", id="dot"),
        pytest.param("+1 agreed", id="plus"),
        pytest.param("<tag> text", id="angle-bracket"),
        pytest.param("\u2022 item", id="bullet"),
        pytest.param("\u2014 text", id="long-dash"),
    ],
)
def test_typed_returns_none_for_stray_text_with_an_unusual_first_character(line):
    for earlier in (["name: a"], ["name: a", 'first: "open']):
        assert typed_fields(_doc(*earlier, line, "last: end")) == (None, [])


@pytest.mark.parametrize(
    "line",
    [
        ".env: x",
        ".env files:",
        ".env : x",
        "+1: agreed",
        "<tag>: text",
        "\u2022 item: x",
        "\u2014 text:",
        '"quoted text"',
        "'quoted text'",
        "[a text",
        "] text",
        "{a text",
        "} text",
        ", text",
        "&a text",
        "*a text",
        "!a text",
        "|a text",
        ">a text",
        "%a text",
        "@a text",
        "`a text",
    ],
)
def test_typed_rejects_the_document_for_a_key_shaped_or_indicator_line(line):
    assert typed_fields(_doc("name: a", line, "last: end")) == ({}, [DOCUMENT])


@pytest.mark.parametrize(
    "line",
    ["name:x\t# note: y", "just text\t# note:", "name:x # note: y", "name:x\t# a: b # c"],
)
def test_typed_ignores_a_colon_in_a_comment_after_a_tab_or_space(line):
    assert typed_fields(_doc(line)) == (None, [])
    assert typed_fields(_doc("name: a", line, "last: end")) == (None, [])


@pytest.mark.parametrize("line", ["name:x: y\t# note", "name:x\ty: z", "name:x#\tnote: y"])
def test_typed_rejects_the_document_for_a_colon_outside_a_tab_comment(line):
    assert typed_fields(_doc("name: a", line, "last: end")) == ({}, [DOCUMENT])


def test_typed_rejects_the_document_for_a_tab_after_a_spaced_colon():
    assert typed_fields(_doc("name :\tx")) == ({}, [DOCUMENT])
    assert typed_fields(_doc("before: 1", "name :\tx", "last: end")) == ({}, [DOCUMENT])


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param(["tags: &x\t# note", "- item"], id="anchor-and-tab-comment"),
        pytest.param(["tags:", "-\titem"], id="tab-after-the-item-dash"),
    ],
)
def test_typed_lists_a_list_key_with_a_tab_and_reads_the_next_key(lines):
    _assert_typed(_doc("name: a", *lines, "last: end"), {"name": "a", "last": "end"}, ["tags"])
    _assert_typed(_doc(*lines, "model: opus"), {"model": "opus"}, ["tags"])
