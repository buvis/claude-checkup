"""Extract top-level frontmatter fields from markdown text."""

from __future__ import annotations

import re
from itertools import takewhile

_FENCE = re.compile(r"^---\n(.*?)\n---", re.DOTALL)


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
