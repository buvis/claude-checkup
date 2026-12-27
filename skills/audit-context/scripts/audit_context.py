#!/usr/bin/env python3
"""Audit context-window overhead: estimate always-loaded tokens per component.

Replaces the old hand-counted recipe -- the model can't reliably char-count and
sum across dozens of files, so the same input gave different totals each run.
This does the globbing, counting, token math, classification, and totals in code.

The one thing a script cannot see is the live session's MCP tool list, so the
count is passed in via --mcp-tools (the skill reads it from the deferred list).
"""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

# Bootstrap shared lib; fail loud if missing.
_LIB = Path(__file__).resolve().parents[3] / "lib"
if not _LIB.is_dir():
    sys.exit(f"claude-checkup: shared lib not found at {_LIB}")
if str(_LIB) not in sys.path:
    sys.path.insert(0, str(_LIB))

ALWAYS = "always_loaded"
HIDDEN = "hidden_tax"
ON_DEMAND = "on_demand"

MAX_INPUT_BYTES = 5_000_000


@dataclass(frozen=True)
class Component:
    label: str
    kind: str
    classification: str
    tokens: int


def _record_skip(path: Path | str, skipped: list[str]) -> None:
    if str(path) not in skipped:
        skipped.append(str(path))


def _open_regular(path: Path, limit: int, skipped: list[str]) -> BinaryIO | None:
    """Open a regular file of at most limit bytes; a missing file is silent, others are skipped."""
    try:
        # O_NONBLOCK: opening a FIFO must not wait for a writer.
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (OSError, RuntimeError, ValueError):
        _record_skip(path, skipped)
        return None
    try:
        info = os.fstat(fd)
        if stat.S_ISREG(info.st_mode) and info.st_size <= limit:
            return os.fdopen(fd, "rb")
    except (OSError, RuntimeError, ValueError):
        pass  # recorded below
    os.close(fd)
    _record_skip(path, skipped)
    return None


def _read_bounded(path: Path, skipped: list[str]) -> str | None:
    """Return the text of a UTF-8 file within MAX_INPUT_BYTES, else None."""
    file = _open_regular(path, MAX_INPUT_BYTES, skipped)
    if file is None:
        return None
    try:
        with file:
            data = file.read(MAX_INPUT_BYTES + 1)
        if len(data) <= MAX_INPUT_BYTES:  # the file can grow after fstat
            return data.decode("utf-8")
    except (OSError, RuntimeError, ValueError):
        pass  # recorded below
    _record_skip(path, skipped)
    return None


def _context_window(config: Path, skipped: list[str]) -> int:
    """Return the window of the model in settings.json: 1M for a [1m] model, else 200K."""
    path = config / "settings.json"
    text = _read_bounded(path, skipped)
    if text is None:
        return 200_000
    try:
        settings = json.loads(text)
    except (RuntimeError, ValueError):  # RecursionError on deep nesting
        settings = None
    if not isinstance(settings, dict):
        _record_skip(path, skipped)
        return 200_000
    model = settings.get("model")
    return 1_000_000 if isinstance(model, str) and "[1m]" in model else 200_000


def _counts(path: Path) -> tuple[int, int] | None:
    """Return (chars, words); a missing file counts as zero, an unreadable one is None."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except (FileNotFoundError, NotADirectoryError):
        return 0, 0
    except OSError:
        return None
    return len(text), len(text.split())


def _split_frontmatter(path: Path) -> tuple[int, int] | None:
    """Return (frontmatter_words, body_words). Frontmatter is the name+desc snippet.

    A missing file counts as zero, an unreadable one is None.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except (FileNotFoundError, NotADirectoryError):
        return 0, 0
    except OSError:
        return None
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return len(text[3:end].split()), len(text[end + 4:].split())
        # No closing fence found - treat entire file as frontmatter
        return len(text.split()), 0
    return 0, len(text.split())


def _prose(label: str, kind: str, classification: str, path: Path,
           skipped: list[str]) -> list[Component]:
    from tokens import prose_tokens

    counts = _counts(path)
    if counts is None:
        skipped.append(str(path))
        return []
    _chars, words = counts
    return [Component(label, kind, classification, prose_tokens(words))]


def _authored(label: str, kind: str, path: Path, skipped: list[str]) -> list[Component]:
    """A skill/command: name+desc always loaded, body on demand."""
    from tokens import prose_tokens

    counts = _split_frontmatter(path)
    if counts is None:
        skipped.append(str(path))
        return []
    fm_words, body_words = counts
    return [
        Component(label, kind, ALWAYS, prose_tokens(fm_words)),
        Component(f"{label} (body)", kind, ON_DEMAND, prose_tokens(body_words)),
    ]


def _agent(label: str, path: Path, skipped: list[str]) -> list[Component]:
    """A plugin agent: its description is hidden tax (Agent tool); body on demand."""
    from tokens import prose_tokens

    counts = _split_frontmatter(path)
    if counts is None:
        skipped.append(str(path))
        return []
    fm_words, body_words = counts
    return [
        Component(label, "plugin-agent", HIDDEN, prose_tokens(fm_words)),
        Component(f"{label} (body)", "plugin-agent", ON_DEMAND, prose_tokens(body_words)),
    ]


def _scan_plugins(config: Path, skipped: list[str]) -> list[Component]:
    from plugins import enumerate_plugins, read_installed_plugins

    installed = read_installed_plugins(config)
    components: list[Component] = []
    for info in enumerate_plugins(config / "plugins" / "cache", installed):
        if not info.active_version:
            continue
        root = info.cache_dir / info.active_version
        for agent in sorted(root.glob("agents/*.md")):
            components += _agent(f"{info.name}:{agent.stem}", agent, skipped)
        for skill in sorted(root.glob("skills/*/SKILL.md")):
            components += _authored(
                f"{info.name}:{skill.parent.name}", "plugin-skill", skill, skipped)
        for command in sorted(root.glob("commands/*.md")):
            components += _authored(
                f"{info.name}:{command.stem}", "plugin-command", command, skipped)
    return components


def run(config: Path, mcp_tools: int, window: int | None = None) -> dict:
    from tokens import mcp_name_tokens

    components: list[Component] = []
    skipped: list[str] = []
    if window is None:
        window = _context_window(config, skipped)
    claude_md = config / "CLAUDE.md"
    try:
        mode = claude_md.stat().st_mode
    except (FileNotFoundError, NotADirectoryError):
        pass
    except OSError:
        skipped.append(str(claude_md))
    else:
        if stat.S_ISREG(mode):
            components += _prose("~/.claude/CLAUDE.md", "memory", ALWAYS, claude_md, skipped)
        else:
            skipped.append(str(claude_md))
    for proj_md in sorted(config.glob("projects/*/CLAUDE.md")):
        components += _prose(
            f"{proj_md.parent.name}/CLAUDE.md", "memory", ALWAYS, proj_md, skipped)
    for mem in sorted(config.glob("projects/*/memory/*.md")):
        components += _prose(
            f"{mem.parent.parent.name}/memory/{mem.name}", "memory", ALWAYS, mem, skipped)
    for skill in sorted(config.glob("skills/*/SKILL.md")):
        components += _authored(f"skill:{skill.parent.name}", "user-skill", skill, skipped)
    components += _scan_plugins(config, skipped)
    if mcp_tools > 0:
        components.append(
            Component(f"MCP tool names ({mcp_tools})", "mcp", ALWAYS, mcp_name_tokens(mcp_tools)))

    totals = {
        ALWAYS: sum(c.tokens for c in components if c.classification == ALWAYS),
        HIDDEN: sum(c.tokens for c in components if c.classification == HIDDEN),
        ON_DEMAND: sum(c.tokens for c in components if c.classification == ON_DEMAND),
    }
    loaded = totals[ALWAYS] + totals[HIDDEN]
    components.sort(key=lambda c: c.tokens, reverse=True)
    return {
        "audit": "context",
        "note": "token counts are estimates (word x 1.3, MCP name x 50); "
                "settings.json is read only for the model's window",
        "components": [vars(c) for c in components],
        "skipped": skipped,
        "totals": {**totals, "loaded_overhead": loaded},
        "window": window,
        "pct_of_window": round(100 * loaded / window, 1) if window else None,
    }


def main() -> int:
    from claude_paths import config_dir

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config-dir", type=Path, default=config_dir())
    parser.add_argument("--mcp-tools", type=int, default=0,
                        help="count of live mcp__* tool names (the skill reads this from the session)")
    parser.add_argument("--context-window", type=int, default=None,
                        help="override; default follows the model in settings.json "
                             "(1000000 for [1m], else 200000)")
    args = parser.parse_args()
    json.dump(run(args.config_dir, args.mcp_tools, args.context_window), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
