"""Memory hygiene: MEMORY.md index consistency, types, missing cited paths, age.

Index parsing extracts every .md link target regardless of surrounding
punctuation, and the type parse finds `type:` whether top-level or nested under
`metadata:` -- so a slightly different bullet/frontmatter style no longer floods
the report with false "missing index" / "no type" findings.

A memory that cites a path that does not exist is a LOW to verify. Age alone
proves nothing, so it is INFO at most, and only while the project is active.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

from claude_paths import STALENESS_DAYS, last_session_date
from findings import Finding

KNOWN_TYPES = frozenset({"user", "feedback", "project", "reference"})
_LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
_TYPE = re.compile(r"^\s*type:\s*([A-Za-z]+)", re.MULTILINE)
# Applied to one whitespace-delimited chunk, at its start or after an opening delimiter.
_PATH = re.compile(r"""(?<![^`"'(\[=])~?/[^`"'(),;|]*""")
_SUFFIX = re.compile(r"(?:#[^/]*|:\d+(?:-\d+)?(?::\d+)?)$")
# Templates, escaped spaces, NUL and colon-joined lists: not one literal path.
_NOT_LITERAL = re.compile(r"[*?<>{}$\[\]\\\0…]|:[/~]")
_TEMP_DIRS = ("/tmp/", "/private/tmp/", "/var/folders/", "/private/var/folders/")


def parse_index(text: str) -> set[str]:
    """Referenced .md filenames (basenames) from MEMORY.md list items."""
    names: set[str] = set()
    for line in text.splitlines():
        stripped = line.lstrip()
        if not stripped.startswith(("-", "*")):
            continue
        for match in _LINK.finditer(stripped):
            target = match.group(1)
            if target.endswith(".md"):
                names.add(Path(target).name)
    return names


def parse_type(text: str) -> str | None:
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    block = text[3:end] if end != -1 else text
    match = _TYPE.search(block)
    return match.group(1) if match else None


def _mtime(path: Path) -> datetime:
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)


def _missing_paths(text: str, config: Path) -> Iterator[tuple[int, str, str]]:
    """Yield (line number, token, line) at the first citation of each missing path."""
    config_roots = tuple(os.path.join(str(root), "") for root in (config, config.resolve()))
    seen: set[str] = set()
    for line_no, line in enumerate(text.split("\n"), 1):
        for chunk in line.split():
            for match in _PATH.finditer(chunk):
                # "..." is tested here: the trailing-dot strip below would remove it.
                if "://" in chunk[:match.start()] or "..." in _SUFFIX.sub("", match.group()):
                    continue
                token = _SUFFIX.sub("", match.group().rstrip(".:!]")).rstrip(".:")
                if token in seen:
                    continue
                seen.add(token)
                if _NOT_LITERAL.search(token):
                    continue
                if token.startswith(_TEMP_DIRS) and not token.startswith(config_roots):
                    continue
                if _is_missing(token):
                    yield line_no, token, line


def _is_missing(token: str) -> bool:
    """True only when the path is provably absent."""
    if token.startswith("/"):
        # Slash commands and URL routes look like absolute paths.
        parts = [part for part in token.split("/") if part]
        if len(parts) < 2 or not os.path.isdir(f"/{parts[0]}"):
            return False
    path = os.path.expanduser(token)
    try:
        os.stat(path)
        return False
    except (FileNotFoundError, NotADirectoryError):
        pass
    except (OSError, ValueError):
        return False  # unreadable or not a valid path: nothing is proven
    parent, name = os.path.split(path)
    try:
        siblings = os.listdir(parent)
    except OSError:
        return True
    # A path with spaces was cut at its first space.
    return not any(sibling.startswith(f"{name} ") for sibling in siblings)


def check_memory(config: Path, now: datetime) -> list[Finding]:
    findings: list[Finding] = []
    for memory_dir in sorted(config.glob("projects/*/memory")):
        if not memory_dir.is_dir():
            continue
        project = memory_dir.parent.name
        present = {p.name for p in memory_dir.glob("*.md") if p.name != "MEMORY.md"}

        index_file = memory_dir / "MEMORY.md"
        if index_file.is_file():
            referenced = parse_index(index_file.read_text(encoding="utf-8", errors="replace"))
            for ref in sorted(referenced - present):
                findings.append(Finding(
                    "MEDIUM", f"orphan index entry in {project}: MEMORY.md references missing {ref}",
                    "Remove the stale pointer from MEMORY.md", str(index_file), audit="filesystem"))
            for name in sorted(present - referenced):
                findings.append(Finding(
                    "LOW", f"missing index entry in {project}: {name} is not listed in MEMORY.md",
                    "Add a pointer line to MEMORY.md", str(memory_dir / name), audit="filesystem"))

        # Type, cited paths and age run on every memory file, indexed or not.
        findings.extend(_staleness(config, memory_dir, present, now))
    return findings


def _staleness(config: Path, memory_dir: Path, present: set[str], now: datetime) -> list[Finding]:
    findings: list[Finding] = []
    project = memory_dir.parent.name
    last = last_session_date(memory_dir.parent)
    active = last is not None and (now - last).days <= STALENESS_DAYS["project_orphan"]
    for name in sorted(present):
        path = memory_dir / name
        text = path.read_text(encoding="utf-8", errors="replace")
        mtype = parse_type(text)
        age = (now - _mtime(path)).days
        if mtype not in KNOWN_TYPES:
            findings.append(Finding(
                "LOW", f"{project}/{name}: missing or unknown memory type",
                "Add a valid type (user/feedback/project/reference) to the frontmatter",
                str(path), audit="filesystem"))
        elif active and mtype in ("project", "user"):
            limit = STALENESS_DAYS[f"memory_{mtype}"]
            if age > limit:
                findings.append(Finding(
                    "INFO", f"{project}/{name}: {mtype} memory is {age}d old (>{limit}d)",
                    "", str(path), audit="filesystem"))

        quoted_line = 0
        first_token = ""
        for line_no, token, line in _missing_paths(text, config):
            if line_no == quoted_line:
                cited = f"cited on the same line as {first_token}"
            else:
                quoted_line, first_token = line_no, token
                cited = f"cited as: {line.strip()}"
            findings.append(Finding(
                "LOW", f"{project}/{name}: memory cites missing path {token}, {cited}",
                "verify - the memory may document the removal itself",
                str(path), line_no, audit="filesystem"))
    return findings
