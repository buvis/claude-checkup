"""Extract top-level frontmatter fields from markdown text."""

from __future__ import annotations

import re
from enum import Enum, auto
from itertools import takewhile

DOCUMENT = ""  # listed by typed_fields when the whole block is too complex

_FENCE = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
_FENCE_END = re.compile(r" *(?:\n|\Z)")
_FORBIDDEN = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u2028\u2029\ufffe\uffff]")
_MAPPING_SIGN = re.compile(r"[:{]|^ *\?", re.MULTILINE)
_CONTENT = re.compile(r"[ \t]*[^ \t#]")  # not a blank line, not a comment line
_KEY_LINE = re.compile(r"([A-Za-z][A-Za-z0-9_-]*):(?:[ \t]+(.*))?")
_KEY_AND_QUOTED = re.compile(r"""[^:]+: +(?:'(?:[^']|'')*'|"[^"]*")""")
_INDENTED = re.compile(r" ")
_INDENTED_OR_ITEM = re.compile(r" |-(?:[ \t]|$)")
_ITEM = re.compile(r"( *)- +(.+)")
_BLOCK_MARKER = re.compile(r"[|>][+-]?(?: +#.*)?")
_FOLD = re.compile(r"(?<=[^\n])\n(\n*)(?=[^\n])")
_SINGLE_QUOTED = re.compile(r"'((?:[^']|'')*)'(?: +#.*)?")
_DOUBLE_QUOTED = re.compile(r'"([^"\\]*)"(?: +#.*)?')
_INTEGER = re.compile(r"[-+]?(?:0|[1-9][0-9]{0,17})")
_ONLY_PROPERTIES = re.compile(r"(?:[&!][^ \t]*(?:[ \t]+|\Z))+(?:#.*)?")
_COMMENT = re.compile(r"[ \t]#")
_DOCUMENT_MARKER = re.compile(r"(?:\.\.\.|---)(?:[ \t]|$)")
_CLOSER_LINE = re.compile(r"""[\]}"'](?:[ \t]*[\]}"',])*(?:[ \t]+#.*)?""")
_INDICATORS = " \t-?:,[]{}#&*!|>'\"%@`"  # plain text does not start with these
_KEYWORDS = {
    **dict.fromkeys(("", "~", "null", "Null", "NULL")),
    **dict.fromkeys(("yes", "Yes", "YES", "true", "True", "TRUE", "on", "On", "ON"), True),
    **dict.fromkeys(("no", "No", "NO", "false", "False", "FALSE", "off", "Off", "OFF"), False),
}


class _Unread(Enum):
    """Why a value was not read."""

    KEY = auto()  # too complex, but it ends where the next key starts
    NOT_A_MAPPING = auto()  # invalid YAML: a second `: ` in a plain value


def fields(text: str) -> dict[str, str]:
    """Return the top-level `key: value` pairs of a leading frontmatter block."""
    match = _FENCE.match(text)
    if not match:
        return {}
    lines = match.group(1).split("\n")
    result: dict[str, str] = {}
    for index, line in enumerate(lines):
        key, colon, rest = line.partition(":")
        if not colon or line.startswith((" ", "\t")) or key in result:
            continue
        value = rest.strip()
        if value in (">-", ">", "|", "|-"):
            block = takewhile(lambda item: item.startswith(("  ", "\t")), lines[index + 1 :])
            value = " ".join(item.strip() for item in block)
        elif len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        result[key] = value
    return result


def typed_fields(text: str) -> tuple[dict[str, str | bool | int | list[str] | None] | None, list[str]]:
    """Return the typed top-level fields and the keys that are too complex to read.

    Only a strict subset of YAML is read. `({}, [DOCUMENT])` means that a line is
    outside that subset, and `(None, [])` that the block is not a mapping.
    """
    match = _FENCE.match(text)
    if not match:
        return {}, []
    block = match.group(1)
    if _FORBIDDEN.search(block) or not _FENCE_END.match(text, match.end()):
        return {}, [DOCUMENT]
    lines = block.split("\n")
    first = next(filter(_CONTENT.match, lines), None)
    if first is None or first.startswith("- ") or not _MAPPING_SIGN.search(block):
        return None, []
    values: dict = {}
    too_complex: dict[str, None] = {}
    index = 0
    while index < len(lines):
        if not _CONTENT.match(lines[index]):
            index += 1
            continue
        key_line = _KEY_LINE.fullmatch(lines[index].rstrip(" "))
        if not key_line:
            return (None, []) if _is_stray(lines[index]) else ({}, [DOCUMENT])
        key, start = key_line.group(1), index
        raw = key_line.group(2) or ""
        value, index = _read_value(raw, lines, start + 1)
        if _has_unquoted_tab(lines[start:index]):
            value = _Unread.KEY
        if value is _Unread.KEY:
            index = _skip_closers(lines, index)
        if value is _Unread.NOT_A_MAPPING:
            return None, []
        if value is _Unread.KEY:
            too_complex[key] = None
        values[key] = value
    return {key: value for key, value in values.items() if key not in too_complex}, list(too_complex)


def _skip_closers(lines: list[str], index: int) -> int:
    """Return the index after the lines that continue the value ending at `index`, if a column-0 closer line follows it."""
    end, found = index, False
    while end < len(lines):
        if _CLOSER_LINE.fullmatch(lines[end].rstrip(" \t")):
            found = True
        elif _INDENTED.match(lines[end]) is None and _CONTENT.match(lines[end]):
            break
        end += 1
    return end if found else index


def _has_unquoted_tab(key_lines: list[str]) -> bool:
    """Tell whether a key holds a tab outside its quoted value. Column-0 comments are not part of it."""
    text = "\n".join(line for line in key_lines if not line.startswith("#"))
    quoted = _KEY_AND_QUOTED.match(text)
    return "\t" in text[quoted.end() if quoted else 0 :]


def _read_value(raw: str, lines: list[str], start: int) -> tuple[object, int]:
    """Read the value that `raw` begins; `start` is the line after it. Also return the next index."""
    if _BLOCK_MARKER.fullmatch(raw):
        return _read_block_scalar(raw, lines, start)
    filled = raw != "" and raw[0] != "#"
    owned = _INDENTED if filled and not _ONLY_PROPERTIES.fullmatch(raw) else _INDENTED_OR_ITEM
    end = start
    while end < len(lines) and (owned.match(lines[end]) or not _CONTENT.match(lines[end])):
        end += 1
    body = [line for line in lines[start:end] if _CONTENT.match(line)]
    if filled and body and _starts_text(raw):
        return _Unread.NOT_A_MAPPING if any(map(_has_value_sign, [raw, *body])) else _Unread.KEY, end
    if filled:
        return (_Unread.KEY if body else _read_scalar(raw)), end
    return (_read_nested(body) if body else None), end


def _read_block_scalar(marker: str, lines: list[str], start: int) -> tuple[object, int]:
    """Read the body of a `|` or `>` value. Also return the next index."""
    folded, chomping = marker[0] == ">", marker[1:2]
    end = start
    while end < len(lines) and (lines[end][:1] in ("", " ") or (not _CONTENT.match(lines[end]) and lines[end][0] == "\t")):
        end += 1
    body = lines[start:end]
    indents = [len(line) - len(line.lstrip(" ")) for line in body if line.strip(" ")]
    if not indents:
        return (_Unread.KEY if body and chomping == "+" else ""), end
    base = indents[0]
    long_blank = any(len(line) > base and not line.strip(" ") for line in body)
    if min(indents) < base or long_blank or (folded and max(indents) > base):
        return _Unread.KEY, end
    text = "\n".join(line[base:] for line in body)
    if end < len(lines):
        text += "\n"
    if folded:
        text = _FOLD.sub(lambda match: match.group(1) or " ", text)
    if chomping == "+":
        return text, end
    stripped = text.rstrip("\n")
    return (stripped if chomping == "-" else text[: len(stripped) + 1]), end


def _read_nested(body: list[str]) -> object:
    """Read the lines below an empty value: a one-level list of text, or too complex."""
    items = [_ITEM.fullmatch(line) for line in body]
    if all(items) and len({item.group(1) for item in items}) == 1:
        values = [_read_scalar(item.group(2).rstrip(" ")) for item in items]
        if all(isinstance(value, str) for value in values):
            return values
    return _Unread.KEY


def _read_scalar(raw: str) -> object:
    """Read a one-line value without surrounding spaces."""
    if raw.startswith("'"):
        quoted = _SINGLE_QUOTED.fullmatch(raw)
        return quoted.group(1).replace("''", "'") if quoted else _Unread.KEY
    if raw.startswith('"'):
        quoted = _DOUBLE_QUOTED.fullmatch(raw)
        return quoted.group(1) if quoted else _Unread.KEY
    value = "" if raw.startswith("#") else raw.partition(" #")[0].rstrip(" ")
    if value in _KEYWORDS:
        return _KEYWORDS[value]
    if _INTEGER.fullmatch(value):
        return int(value)
    if not _starts_text(value):
        return _Unread.KEY
    if _has_value_sign(value):
        return _Unread.NOT_A_MAPPING
    return value


def _starts_text(value: str) -> bool:
    """Tell whether a value starts as plain text. `-demo` does, as in YAML."""
    return value[0].isalpha() or value[0] in "_(/$" or (value[0] == "-" and value[1:2].isalpha())


def _has_value_sign(line: str) -> bool:
    """Tell whether plain text holds a `: ` or a last `:`, which YAML rejects there."""
    text = _COMMENT.split(line, maxsplit=1)[0]
    return ": " in text or ":\t" in text or text.endswith(":")


def _is_stray(line: str) -> bool:
    """Tell whether YAML rejects this column-0 line between the keys of a mapping."""
    if line.startswith("- ") or line == "-":
        return True
    if _DOCUMENT_MARKER.match(line):
        return False
    plain = line[0] not in _INDICATORS or (line[0] in "-?:" and line[1:2] not in ("", " ", "\t"))
    return plain and not _has_value_sign(line)
