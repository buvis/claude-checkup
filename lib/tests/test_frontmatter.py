"""Tests for frontmatter field extraction from markdown files."""

from pathlib import Path
from time import perf_counter

import pytest
from frontmatter import DOCUMENT, fields, typed_fields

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


def _assert_typed(text: str, values: dict, too_complex: list) -> None:
    """Compare value types too, because True == 1 and False == 0."""
    result = typed_fields(text)
    assert result == (values, too_complex)
    assert {key: type(value) for key, value in result[0].items()} == {
        key: type(value) for key, value in values.items()
    }


def test_document_marker_is_the_empty_string():
    assert DOCUMENT == ""


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty-input"),
        pytest.param("# Title\n\nname: alpha\n", id="no-frontmatter"),
        pytest.param("---\nname: alpha\n", id="unclosed-fence"),
        pytest.param("\n---\nname: alpha\n---\n", id="fence-after-blank-line"),
        pytest.param("---\r\nname: alpha\r\n---\r\n", id="crlf-opening-fence"),
        pytest.param("---\n---", id="adjacent-fences"),
        pytest.param("---\n---\n", id="adjacent-fences-with-newline"),
    ],
)
def test_typed_reports_nothing_without_a_frontmatter_block(text):
    assert typed_fields(text) == ({}, [])


@pytest.mark.parametrize("ending", ["---", "---\n", "---   ", "---  \nother: [body]\n\ttab \u2028 \x00\n"])
def test_typed_reads_only_the_block_before_a_clean_closing_fence(ending):
    _assert_typed(f"---\nname: alpha\n{ending}", {"name": "alpha"}, [])


@pytest.mark.parametrize("ending", ["----\n", "--- x\n", "---x: y\n", "---\t\n", "---\r\n", "--- # note\n"])
def test_typed_rejects_the_document_when_text_follows_the_closing_fence(ending):
    assert typed_fields(f"---\nname: alpha\n{ending}") == ({}, [DOCUMENT])


@pytest.mark.parametrize(
    "char",
    [
        *("\t", "\r", "\x00", "\x01", "\x08", "\x0b", "\x0c", "\x1b", "\x1c", "\x7f", "\x80", "\x85", "\x9f"),
        *("\u2028", "\u2029", "\ufffe", "\uffff"),
    ],
    ids=ascii,
)
@pytest.mark.parametrize(
    "template", ["name: al{}pha", "name: 'al{}pha'", "name: alpha{}", "# no{}te", "name: |\n  al{}pha"]
)
def test_typed_rejects_the_document_for_a_forbidden_character_anywhere(template, char):
    assert typed_fields(_doc("first: x", template.format(char), "last: y")) == ({}, [DOCUMENT])


@pytest.mark.parametrize(
    "raw, expected",
    [
        pytest.param("alpha", "alpha", id="plain"),
        pytest.param("  beta gamma   ", "beta gamma", id="surrounding-spaces-stripped"),
        pytest.param("alpha\u00a0", "alpha\u00a0", id="only-ascii-spaces-stripped"),
        pytest.param("http://x:80/y", "http://x:80/y", id="colon-without-space"),
        pytest.param("a :b", "a :b", id="colon-after-space"),
        pytest.param('say "hi" it\'s [x', 'say "hi" it\'s [x', id="inner-punctuation-kept"),
        pytest.param("a # note: b", "a", id="comment-removed"),
        pytest.param("a#b", "a#b", id="hash-without-space-kept"),
        pytest.param("_private", "_private", id="underscore-start"),
        pytest.param("(maybe)", "(maybe)", id="parenthesis-start"),
        pytest.param("/usr/bin", "/usr/bin", id="slash-start"),
        pytest.param("$HOME", "$HOME", id="dollar-start"),
        pytest.param("\u010de\u0161tina", "\u010de\u0161tina", id="latin-letter-with-mark"),
        pytest.param("\u65e5\u672c", "\u65e5\u672c", id="cjk-letter"),
        pytest.param("ship \U0001f680 now", "ship \U0001f680 now", id="astral-symbol-kept"),
        pytest.param("-x", "-x", id="dash-before-a-letter"),
        pytest.param("'gamma: delta'", "gamma: delta", id="single-quoted"),
        pytest.param("'it''s'", "it's", id="doubled-single-quote"),
        pytest.param(r"'a\b'", r"a\b", id="backslash-in-single-quotes"),
        pytest.param("''", "", id="empty-single-quoted"),
        pytest.param('"alpha # beta"', "alpha # beta", id="double-quoted-hash"),
        pytest.param('"it\'s"', "it's", id="single-quote-in-double-quotes"),
        pytest.param('""', "", id="empty-double-quoted"),
        pytest.param('" padded "', " padded ", id="spaces-inside-quotes-kept"),
        pytest.param('"a"  # note', "a", id="comment-after-double-quotes"),
        pytest.param("'b' # it's", "b", id="comment-after-single-quotes"),
        pytest.param('"true"', "true", id="quoted-boolean-is-text"),
        pytest.param("'12'", "12", id="quoted-digits-are-text"),
        pytest.param('"null"', "null", id="quoted-null-is-text"),
    ],
)
def test_typed_reads_text_scalars(raw, expected):
    _assert_typed(_doc(f"first: {raw}", "last: end"), {"first": expected, "last": "end"}, [])


@pytest.mark.parametrize(
    "words, expected",
    [
        (["", " ", "~", "null", "Null", "NULL", "# note", "  # note: x", "~ # note"], None),
        (["yes", "Yes", "YES", "true", "True", "TRUE", "on", "On", "ON", "true # note"], True),
        (["no", "No", "NO", "false", "False", "FALSE", "off", "Off", "OFF", "false # note"], False),
    ],
    ids=["none", "true", "false"],
)
def test_typed_reads_keyword_scalars(words, expected):
    for word in words:
        _assert_typed(_doc(f"first: {word}", "last: end"), {"first": expected, "last": "end"}, [])


@pytest.mark.parametrize("word", ["nUll", "nullable", "none", "tRue", "truest", "y", "n", "yes please", "offset"])
def test_typed_keeps_words_that_resemble_keywords_as_text(word):
    _assert_typed(_doc(f"first: {word}"), {"first": word}, [])


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("0", 0),
        ("1", 1),
        ("42", 42),
        ("-7", -7),
        ("+8", 8),
        ("12 # note", 12),
        ("123456789012345678", 123456789012345678),
    ],
)
def test_typed_reads_plain_digits_as_integers(raw, expected):
    _assert_typed(_doc(f"first: {raw}", "last: end"), {"first": expected, "last": "end"}, [])


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param("[a, b]", id="flow-sequence"),
        pytest.param("[]", id="empty-flow-sequence"),
        pytest.param("[a] # note", id="flow-sequence-with-comment"),
        pytest.param("{a: 1}", id="flow-mapping"),
        pytest.param("[a, [b]]", id="nested-flow-sequence"),
        pytest.param("[a, 'b']", id="flow-sequence-with-quotes"),
        pytest.param("{a: [1]}", id="flow-sequence-in-flow-mapping"),
        pytest.param("{}", id="empty-flow-mapping"),
        pytest.param("&anchor text", id="anchor"),
        pytest.param("&anchor text: more", id="anchor-with-colon-space"),
        pytest.param("*alias", id="alias"),
        pytest.param("1234567890123456789", id="nineteen-digits"),
        pytest.param("007", id="leading-zero"),
        pytest.param("-010", id="negative-leading-zero"),
        pytest.param("+07", id="positive-leading-zero"),
        pytest.param("\u0663", id="arabic-digit"),
        pytest.param("1\u0663", id="arabic-digit-after-ascii-digit"),
        pytest.param("0x1F", id="hexadecimal"),
        pytest.param("1_000", id="digit-separator"),
        pytest.param("1.5", id="float"),
        pytest.param("+1.5", id="signed-float"),
        pytest.param("2024-01-31", id="date"),
        pytest.param("3 items", id="text-after-digit"),
        pytest.param("1: 2", id="digit-with-colon-space"),
        pytest.param(".inf", id="infinity"),
        pytest.param("+.inf", id="signed-infinity"),
        pytest.param("-.inf", id="negative-infinity"),
        pytest.param("-.5", id="dash-before-a-dot"),
        pytest.param("- a", id="item-on-the-key-line"),
        pytest.param("-", id="bare-dash"),
        pytest.param("]x", id="closing-bracket"),
        pytest.param("}x", id="closing-brace"),
        pytest.param(", x", id="comma"),
        pytest.param("~/bin", id="tilde-path"),
        pytest.param("=", id="equals"),
        pytest.param("<<", id="merge"),
        pytest.param("?x", id="question-mark"),
        pytest.param("!tag x", id="tag"),
        pytest.param("%x", id="percent"),
        pytest.param("@x", id="at-sign"),
        pytest.param("`x`", id="backtick"),
        pytest.param("\u2192 x", id="symbol"),
        pytest.param("\u00a0alpha", id="no-break-space"),
        pytest.param("|2", id="literal-indent-indicator"),
        pytest.param("| text", id="text-after-literal-marker"),
        pytest.param(">#x", id="hash-glued-to-folded-marker"),
        pytest.param("> quoted reply", id="text-after-folded-marker"),
        pytest.param('> "open', id="open-quote-after-folded-marker"),
        pytest.param('"a" b', id="text-after-double-quotes"),
        pytest.param("'a' b", id="text-after-single-quotes"),
        pytest.param('"a"#b', id="hash-glued-to-quotes"),
        pytest.param("\"a\" b # it's", id="odd-quote-in-comment-after-quotes"),
        pytest.param(r'"a\nb"', id="backslash-escape"),
        pytest.param(r'"say \"hi\""', id="escaped-quote"),
        pytest.param(r'"a\\"', id="escaped-backslash-before-closing-quote"),
        pytest.param(r'"a\"] } # b"', id="closers-and-hash-after-escaped-quote"),
        pytest.param('{note: "Issue #123"}', id="hash-in-quotes-in-flow-mapping"),
        pytest.param('{a: "b # c"}', id="spaced-hash-in-quotes-in-flow-mapping"),
        pytest.param("{author: \"O'Brien\"}", id="apostrophe-in-quotes-in-flow-mapping"),
        pytest.param("[\"]\", '}']", id="closers-in-quotes-in-flow-sequence"),
        pytest.param(r'["a\"]", b]', id="escaped-quote-in-flow-sequence"),
        pytest.param("['it''s']", id="doubled-quote-in-flow-sequence"),
        pytest.param(r"['a\']", id="backslash-in-single-quotes-in-flow-sequence"),
        pytest.param("[a#b]", id="hash-without-space-in-flow-sequence"),
        pytest.param("[a] # it's [open", id="odd-quote-in-comment-after-flow-sequence"),
        pytest.param('{a: 1} # say "hi', id="odd-quote-in-comment-after-flow-mapping"),
        pytest.param('!!str "first"', id="tagged-quotes"),
        pytest.param("!!str \"it's # ]\"", id="tagged-quotes-with-punctuation"),
    ],
)
def test_typed_lists_the_key_of_a_too_complex_scalar(raw):
    _assert_typed(_doc("before: 1", f"first: {raw}", "last: end"), {"before": 1, "last": "end"}, ["first"])


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param('"open', id="unterminated-double-quote"),
        pytest.param("'open", id="unterminated-single-quote"),
        pytest.param("'it's'", id="undoubled-single-quote"),
        pytest.param('"a" "b', id="open-quote-after-double-quotes"),
        pytest.param(r'"a\"', id="escaped-closing-quote"),
        pytest.param("[a, b", id="unclosed-flow-sequence"),
        pytest.param("{a: 1", id="unclosed-flow-mapping"),
        pytest.param("[a, [b]", id="unclosed-outer-flow-sequence"),
        pytest.param("[a, 'b]", id="unclosed-quote-in-flow-sequence"),
        pytest.param("{a: [1}", id="unclosed-flow-sequence-in-flow-mapping"),
        pytest.param("[a, # b]", id="closing-bracket-in-comment"),
        pytest.param('{a: "b}"', id="closing-brace-in-quotes"),
        pytest.param(r'["a\"]', id="escaped-quote-before-closing-bracket"),
        pytest.param("['a'']", id="doubled-quote-before-closing-bracket"),
        pytest.param(r"['a\', 'b]", id="open-quote-after-backslash-in-single-quotes"),
        pytest.param('!!str "first', id="unclosed-tagged-double-quote"),
        pytest.param("!!str 'first", id="unclosed-tagged-single-quote"),
        pytest.param("!!seq [a", id="unclosed-tagged-flow-sequence"),
        pytest.param('&x "a', id="unclosed-anchored-quote"),
    ],
)
def test_typed_lists_only_the_key_of_an_open_value(raw):
    text = _doc("name: alpha", "tags: [a]", f"first: {raw}", "last: end")
    _assert_typed(text, {"name": "alpha", "last": "end"}, ["tags", "first"])


@pytest.mark.parametrize(
    "lines, values, too_complex",
    [
        pytest.param(
            ["name: x", "metadata:", "  title: the users' guide", "context: thread"],
            {"name": "x", "context": "thread"},
            ["metadata"],
            id="odd-quote-in-nested-map",
        ),
        pytest.param(
            ["name: x", "allowed-tools: [Bash(git:*), Read]", "context: thread"],
            {"name": "x", "context": "thread"},
            ["allowed-tools"],
            id="flow-sequence-of-tools",
        ),
        pytest.param(["first: [a, b", "last: end"], {"last": "end"}, ["first"], id="unclosed-flow-sequence"),
        pytest.param(
            ["name: demo", 'description: "first', 'context: thread"'],
            {"name": "demo", "context": 'thread"'},
            ["description"],
            id="quote-closing-on-a-key-line",
        ),
        pytest.param(
            ["name: demo", 'description: !!str "first', 'context: thread"'],
            {"name": "demo", "context": 'thread"'},
            ["description"],
            id="tagged-quote-closing-on-a-key-line",
        ),
    ],
)
def test_typed_confines_an_unreadable_value_to_its_own_key(lines, values, too_complex):
    _assert_typed(_doc(*lines), values, too_complex)


@pytest.mark.parametrize(
    "lines, expected",
    [
        pytest.param(["Name: a", "name: b", "n_2-X: c"], {"Name": "a", "name": "b", "n_2-X": "c"}, id="key-chars"),
        pytest.param(
            ["on: a", "yes: b", "true: c", "null: d"],
            {"on": "a", "yes": "b", "true": "c", "null": "d"},
            id="keyword-keys-stay-text",
        ),
        pytest.param(
            ["# note: x", "", "name: a", "  # it's [open", "   ", "#", "model: b"],
            {"name": "a", "model": "b"},
            id="blank-and-comment-lines-skipped",
        ),
        pytest.param(["name: a", "name: 2"], {"name": 2}, id="last-repeated-key-wins"),
        pytest.param(["name: a", "name:"], {"name": None}, id="last-repeated-key-wins-when-empty"),
        pytest.param(["name:", "model: b"], {"name": None, "model": "b"}, id="bare-key"),
        pytest.param(["name:", "  # note", "", "model: b"], {"name": None, "model": "b"}, id="only-comment-below"),
    ],
)
def test_typed_reads_key_lines(lines, expected):
    _assert_typed(_doc(*lines), expected, [])


@pytest.mark.parametrize(
    "line",
    [
        pytest.param('"name": x', id="double-quoted-key"),
        pytest.param("'name': x", id="single-quoted-key"),
        pytest.param("? name: x", id="explicit-key"),
        pytest.param("? name", id="explicit-key-without-colon"),
        pytest.param("-x: y", id="dash-key"),
        pytest.param("<<: *base", id="merge-key"),
        pytest.param("{name: x}", id="flow-mapping-root"),
        pytest.param("{}", id="empty-flow-mapping-root"),
        pytest.param("  name: x", id="indented-root"),
        pytest.param("name : x", id="space-before-colon"),
        pytest.param("9name: x", id="digit-key"),
        pytest.param("_name: x", id="underscore-key"),
        pytest.param("na.me: x", id="dotted-key"),
        pytest.param("n\u00e1me: x", id="non-ascii-key"),
    ],
)
def test_typed_rejects_the_document_for_a_first_line_outside_the_grammar(line):
    assert typed_fields(_doc(line)) == ({}, [DOCUMENT])
    assert typed_fields(_doc("# note", line, "last: [a]")) == ({}, [DOCUMENT])


@pytest.mark.parametrize(
    "line",
    [
        *("...", "? x", "{}", '"name": x', "name : x", "<<: *base"),
        *('"just text"', "'just text'", "-x: y"),
        *("a#b: c", "just#x: y"),
        *("&a key: x", "!!str key: x", "~: x", "+1: x", "[a, b]"),
    ],
)
def test_typed_drops_keys_already_read_when_a_later_line_is_outside_the_grammar(line):
    assert typed_fields(_doc("name: alpha", "tags: [a]", line)) == ({}, [DOCUMENT])


STRAY_LINES = [
    *("just text", "just text # note: x", "9 lives", "_x", "(note)", "/usr/bin", "$HOME", "-x"),
    *("- more", "- a: b", "-", "name:x", "just http://x", "name :x", "name:x # note: y"),
    *("name:1", "see http://x:80/y", "a:b:c", "9:30 standup", "_x:y", "-x:y", "\u010de\u0161tina text"),
]


@pytest.mark.parametrize("line", STRAY_LINES)
@pytest.mark.parametrize(
    "earlier",
    [
        pytest.param(["name: alpha"], id="plain"),
        pytest.param(["name: alpha", "", "# it's"], id="plain-then-comment"),
        pytest.param(["name: one", "  two"], id="wrapped-plain"),
        pytest.param([r'name: "a\tb"'], id="escaped"),
        pytest.param(["name: [a]"], id="flow-sequence"),
        pytest.param(["name: |", "  it's [open"], id="block-scalar"),
        pytest.param(["name: >2", "  it's [open"], id="unreadable-block-marker"),
    ],
)
def test_typed_returns_none_for_a_stray_line_after_a_closed_value(earlier, line):
    assert typed_fields(_doc("first: x", *earlier, line, "last: end")) == (None, [])


@pytest.mark.parametrize("line", STRAY_LINES)
def test_typed_returns_none_for_a_stray_line_after_an_open_value(line):
    for earlier in ('name: "open', "name: [a", "name: !!str 'open"):
        assert typed_fields(_doc("first: x", earlier, line, "last: end")) == (None, [])


def test_typed_rejects_the_document_for_a_second_opening_fence():
    assert typed_fields("---\n---\nname: alpha\n---\n") == ({}, [DOCUMENT])


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param([""], id="blank-line"),
        pytest.param(["", "# note: x", "  # more"], id="only-comments"),
        pytest.param(["- a", "- b"], id="sequence"),
        pytest.param(["# note", "", "- a: 1"], id="sequence-after-comment"),
        pytest.param(["just text"], id="text"),
        pytest.param(["just text", "more text"], id="text-lines"),
        pytest.param(["name:x"], id="no-space-after-colon"),
        pytest.param(["# note", "name:x", "last: [a]"], id="no-space-after-colon-before-a-key"),
        pytest.param(["name: alpha", "tags: [a]", "name:x"], id="no-space-after-colon-after-two-keys"),
        pytest.param(["name: alpha", "tags: [a]", "just http://x"], id="url-in-text-after-two-keys"),
        pytest.param(["name: a: b"], id="colon-space-in-value"),
        pytest.param(["name: use when:"], id="value-ends-in-colon"),
        pytest.param(["name: a: b # note"], id="colon-space-before-comment"),
        pytest.param(["name: use when: # note"], id="colon-end-before-comment"),
        pytest.param(["name: alpha", "tags: [a]", "model: b: c", "last: end"], id="colon-space-after-other-keys"),
        pytest.param(["name: a: b", "# note", "last: end"], id="colon-space-then-comment-line"),
        pytest.param(["name: a: b", "  more", "last: end"], id="colon-space-then-wrapped-line"),
        pytest.param(["name: one", "  two: three", "last: end"], id="colon-space-in-wrapped-line"),
        pytest.param(["name: one", "  two", "  use when: # note"], id="colon-end-in-last-wrapped-line"),
        pytest.param(["name:", "just text", "last: end"], id="text-after-empty-value"),
        pytest.param(["tags: &x a", "- b", "last: end"], id="column-zero-item-after-anchored-text"),
        pytest.param(["tags: *x", "- a", "last: end"], id="column-zero-item-after-alias"),
        pytest.param(["metadata:", "  a: it's", "just text"], id="text-after-nested-block"),
    ],
)
def test_typed_returns_none_for_a_block_that_is_not_a_mapping(lines):
    assert typed_fields(_doc(*lines)) == (None, [])


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param(["alpha", "  more"], id="plain"),
        pytest.param(["alpha", "", "  more"], id="plain-after-blank-line"),
        pytest.param(["alpha", "  more", "", "  # it's", "    and more"], id="plain-lines-around-blank-and-comment"),
        pytest.param(["alpha", "  - more"], id="indented-item"),
        pytest.param(["alpha", "  http://x:80/y"], id="colon-without-space"),
        pytest.param(["alpha", "  more # note: x"], id="colon-space-in-comment"),
        pytest.param(['say "hi', "  it's [open"], id="punctuation-in-plain"),
        pytest.param(["true", "  more"], id="boolean-word"),
        pytest.param(['"alpha"', "  more"], id="quoted"),
        pytest.param(["5", "  6"], id="integer"),
        pytest.param(["~", "  more"], id="null-word"),
        pytest.param(["[a]", "  more"], id="flow-sequence"),
        pytest.param(['"one', '  two"'], id="closed-double-quotes"),
        pytest.param(['"one', '  # two"'], id="closed-quotes-on-a-comment-like-line"),
        pytest.param(["'it''s", "", "  two'"], id="closed-single-quotes"),
        pytest.param(['"a ] # b', '  } c"'], id="closed-quotes-with-punctuation"),
        pytest.param([r'"one\"', '  two"'], id="closed-quotes-after-escaped-quote"),
        pytest.param(["[a,", "  b]"], id="closed-flow-sequence"),
        pytest.param(["[a, # it's ]", "  b]"], id="closed-flow-sequence-with-comment"),
        pytest.param(['{a: "}",', "  b: 1}"], id="closed-flow-mapping"),
        pytest.param(['!!str "first', '  second"'], id="closed-tagged-quotes"),
        pytest.param(['"one', "  two"], id="open-double-quote"),
        pytest.param(["'one", "", "  it''s"], id="open-single-quote"),
        pytest.param(['"one"', '  "two'], id="quote-opened-below"),
        pytest.param(['"one', r'  two\"'], id="escaped-closing-quote"),
        pytest.param(['"a', '  # "', '  b"'], id="quote-opened-after-a-comment-like-line"),
        pytest.param(["[a,", "  b"], id="open-flow-sequence"),
        pytest.param(["[a, # it's ]", "  b"], id="open-flow-sequence-with-comment"),
        pytest.param(["[a]", "  [b"], id="bracket-opened-below"),
        pytest.param(["{a: 1,", '  b: "}"'], id="open-flow-mapping"),
        pytest.param(['!!str "first', "  second"], id="open-tagged-quote"),
    ],
)
def test_typed_lists_only_the_key_of_a_value_that_continues(lines):
    text = _doc("before: 1", f"first: {lines[0]}", *lines[1:], "last: end")
    _assert_typed(text, {"before": 1, "last": "end"}, ["first"])


@pytest.mark.parametrize(
    "lines, expected",
    [
        pytest.param(["!!seq", "- a", "- b"], ({"before": 1, "last": "end"}, ["tags"]), id="tag"),
        pytest.param(["&x # note", "- a"], ({"before": 1, "last": "end"}, ["tags"]), id="anchor-with-comment"),
        pytest.param(["&x !!seq", "- a"], ({"before": 1, "last": "end"}, ["tags"]), id="anchor-and-tag"),
        pytest.param(["!!seq", "- 'open"], ({"before": 1, "last": "end"}, ["tags"]), id="open-item"),
    ],
)
def test_typed_gives_column_zero_items_to_a_value_of_only_tags_and_anchors(lines, expected):
    text = _doc("before: 1", f"tags: {lines[0]}", *lines[1:], "last: end")
    assert typed_fields(text) == expected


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


@pytest.mark.parametrize(
    "lines, expected",
    [
        pytest.param(["  - a"], ["a"], id="one-item"),
        pytest.param(["  - b", "  - a", "  - b"], ["b", "a", "b"], id="order-and-duplicates-kept"),
        pytest.param(["- a", "- b"], ["a", "b"], id="column-zero-items"),
        pytest.param(["  - a", "", "# note", "      # note", "  - b"], ["a", "b"], id="blank-and-comment-lines"),
        pytest.param(["  -   a  ", "  - b # note"], ["a", "b"], id="spaces-and-comment-stripped"),
        pytest.param(['  - "yes"', "  - '5'", "  - ''"], ["yes", "5", ""], id="quoted-items"),
        pytest.param(["  - http://x:80/y", "  - a [x", "  - it's"], ["http://x:80/y", "a [x", "it's"], id="plain-text"),
    ],
)
def test_typed_reads_a_one_level_list(lines, expected):
    for key_line in ("tags:", "tags: # note"):
        _assert_typed(_doc(key_line, *lines, "last: end"), {"tags": expected, "last": "end"}, [])


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param(["  author: a", "  version: 1"], id="nested-map"),
        pytest.param(["  a:", "    b: c"], id="two-level-map"),
        pytest.param(["  a: \"x\" 'y' [z] {w}"], id="balanced-quotes-and-brackets"),
        pytest.param(["  - a", "  - yes"], id="boolean-item"),
        pytest.param(["  - 5", "  - a"], id="integer-item"),
        pytest.param(["  - a", "  - ~"], id="null-item"),
        pytest.param(["  - a", "  - # note"], id="comment-only-item"),
        pytest.param(["  - a: b"], id="map-item"),
        pytest.param(["  - use when:"], id="item-ends-in-colon"),
        pytest.param(["  - [a, b]"], id="flow-sequence-item"),
        pytest.param(["  - &x a"], id="anchor-item"),
        pytest.param(["  - 1.5"], id="float-item"),
        pytest.param(["  - a", "  -"], id="indented-bare-dash"),
        pytest.param(["-"], id="column-zero-bare-dash"),
        pytest.param(["- a", "-", "- b"], id="column-zero-bare-dash-between-items"),
        pytest.param(["  - a", "    - b"], id="deeper-item"),
        pytest.param(["  - - a"], id="item-in-an-item"),
        pytest.param(["    - a", "  - b"], id="dedented-item"),
        pytest.param(["  - a", "- b"], id="item-dedented-to-column-zero"),
        pytest.param(["  -a"], id="dash-without-space"),
        pytest.param(["  - a", "    more"], id="multi-line-item"),
        pytest.param(["- a: 1", "  b: 2"], id="column-zero-map-item"),
        pytest.param(["  plain text"], id="indented-text"),
        pytest.param(["  a: it's"], id="apostrophe-in-a-word"),
        pytest.param(["  - 5", "  - it's"], id="apostrophe-in-a-mixed-list"),
        pytest.param(['  - "a" b'], id="text-after-quoted-item"),
        pytest.param(["  - a", r'  - "a\nb"'], id="backslash-escape-item"),
        pytest.param(['  - "one', '    two"'], id="multi-line-quoted-item"),
        pytest.param(['  a: "x', '    y"'], id="multi-line-quotes"),
        pytest.param(["  a: [x,", "    y]"], id="multi-line-flow-sequence"),
        pytest.param([r"""  a: "it's \" ] } # z" """.rstrip()], id="punctuation-in-quotes"),
        pytest.param(["  a: x # it's \"odd ["], id="odd-quote-in-comment"),
        pytest.param(['  a: "open'], id="odd-double-quotes"),
        pytest.param(["  a: 'open"], id="odd-single-quotes"),
        pytest.param(["  a: it's \"open"], id="odd-double-quote-after-apostrophe"),
        pytest.param(["  a: [it's"], id="unclosed-bracket-before-apostrophe"),
        pytest.param(["  a: ['x]"], id="open-quote-after-bracket"),
        pytest.param(["  a: {b:'x}"], id="open-quote-after-colon-in-braces"),
        pytest.param(['  a: "x', "    y"], id="unclosed-multi-line-quote"),
        pytest.param(["  a: [x"], id="unclosed-bracket"),
        pytest.param(["  a: x]"], id="unopened-bracket"),
        pytest.param(["  a: {x"], id="unclosed-brace"),
        pytest.param(["  a: 1", "  b: [x, [y]"], id="unbalanced-second-line"),
        pytest.param(["  - 'open"], id="unterminated-item"),
        pytest.param([r'  - "a\"'], id="item-with-escaped-closing-quote"),
    ],
)
def test_typed_lists_only_the_key_of_a_too_complex_nested_block(lines):
    for key_line in ("metadata:", "metadata: # note"):
        text = _doc("name: alpha", key_line, *lines, "last: end")
        _assert_typed(text, {"name": "alpha", "last": "end"}, ["metadata"])


def test_typed_rejects_the_document_for_a_dash_key_after_an_empty_value():
    assert typed_fields(_doc("name: alpha", "metadata:", "-x: 1", "last: end")) == ({}, [DOCUMENT])


@pytest.mark.parametrize(
    "lines, values, too_complex",
    [
        pytest.param(["z: [a]", "m: b", "a: &x c"], {"m": "b"}, ["z", "a"], id="file-order"),
        pytest.param(
            ["z: one", "  two", "m: b", "y: >2", "  text", 'x: "a', '  b"', "n: c", "a: one", "  two"],
            {"m": "b", "n": "c"},
            ["z", "y", "x", "a"],
            id="file-order-of-multi-line-values",
        ),
        pytest.param(["z: [a", "m: b", 'y: "c', "x: 'd"], {"m": "b"}, ["z", "y", "x"], id="file-order-of-open-values"),
        pytest.param(["z: [a]", "z: b"], {}, ["z"], id="complex-then-simple"),
        pytest.param(["z: b", "z: {a: 1}"], {}, ["z"], id="simple-then-complex"),
        pytest.param(["z: [a]", "m: b", "z:", "  c: d", "z: e"], {"m": "b"}, ["z"], id="listed-once"),
        pytest.param(["z: [a]", "zz: b"], {"zz": "b"}, ["z"], id="shared-prefix-keys-stay-distinct"),
    ],
)
def test_typed_keeps_a_too_complex_key_out_of_the_values(lines, values, too_complex):
    _assert_typed(_doc(*lines), values, too_complex)


def test_typed_reads_a_long_space_run_in_linear_time():
    value = "a" + " " * 100_000 + "b"
    start = perf_counter()
    result = typed_fields(_doc(f"name: {value}"))
    assert perf_counter() - start < 2
    assert result == ({"name": value}, [])
