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
import re
import stat
import sys
from dataclasses import dataclass
from itertools import islice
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
MAX_TOTAL_INPUT_BYTES = 20_000_000  # over every _read_bounded call in one run
MAX_TRANSCRIPT_BYTES = 200_000_000
MAX_DIR_ENTRIES = 10_000

_input_bytes = 0  # read by _read_bounded so far; run() resets it


@dataclass(frozen=True)
class Component:
    label: str
    kind: str
    classification: str
    tokens: int


def _record_skip(path: Path | str, skipped: list[str]) -> None:
    if str(path) not in skipped:
        skipped.append(str(path))


def _resolve(raw: str | Path, base: Path, skipped: list[str]) -> Path | None:
    """Return the real path of raw (relative to base); a missing file is silent."""
    path = base / raw
    try:
        path = base / Path(raw).expanduser()
        # resolve() drops "locked/.." from the text, so check access on the path as written.
        os.stat(path)
        return path.resolve(strict=True)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (OSError, RuntimeError, ValueError):
        _record_skip(path, skipped)
        return None


def _list_dir(directory: Path, skipped: list[str]) -> list[Path]:
    """Return at most MAX_DIR_ENTRIES entries, sorted; a longer directory is also skipped."""
    try:
        with os.scandir(directory) as entries:
            paths = [directory / entry.name for entry in islice(entries, MAX_DIR_ENTRIES + 1)]
    except (FileNotFoundError, NotADirectoryError):
        return []
    except (OSError, RuntimeError, ValueError):
        _record_skip(directory, skipped)
        return []
    if len(paths) > MAX_DIR_ENTRIES:
        _record_skip(directory, skipped)
    return sorted(paths[:MAX_DIR_ENTRIES])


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
    """Return the text of a UTF-8 file within MAX_INPUT_BYTES and the run's budget, else None."""
    global _input_bytes
    limit = min(MAX_INPUT_BYTES, MAX_TOTAL_INPUT_BYTES - _input_bytes)
    file = _open_regular(path, limit, skipped)
    if file is None:
        return None
    try:
        with file:
            data = file.read(limit + 1)
        if len(data) <= limit:  # the file can grow after fstat
            _input_bytes += len(data)
            return data.decode("utf-8")
    except (OSError, RuntimeError, ValueError):
        pass  # recorded below
    _record_skip(path, skipped)
    return None


def _context_window(config: Path, project_dir: Path | None,
                    skipped: list[str]) -> tuple[int, str]:
    """Return the configured model's window and source; project settings come before the user's."""
    from context_window import configured_model, model_window

    paths = [config / "settings.json"]
    if project_dir is not None:
        project = project_dir / ".claude"
        paths = [project / "settings.local.json", project / "settings.json", *paths]
    settings: list[tuple[str, dict]] = []
    for path in paths:
        text = _read_bounded(path, skipped)
        if text is None:
            continue
        try:
            content = json.loads(text)
        except (RuntimeError, ValueError):  # RecursionError on deep nesting
            content = None
        if isinstance(content, dict):
            settings.append((str(path), content))
        else:
            _record_skip(path, skipped)
    model, source = configured_model(settings)
    return model_window(model), source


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


def _project_memory(config: Path, skipped: list[str]) -> list[Path]:
    """Return each project's CLAUDE.md (when present) and memory/*.md."""
    paths: list[Path] = []
    for project in _list_dir(config / "projects", skipped):
        # Not taken from a listing: a long one is truncated and could drop it.
        if _resolve(project / "CLAUDE.md", Path(), skipped):
            paths.append(project / "CLAUDE.md")
        paths += [path for path in _list_dir(project / "memory", skipped)
                  if path.name.endswith(".md")]
    return paths


def _import_targets(text: str) -> list[str]:
    """Return the targets of whole-line @imports outside fenced code blocks."""
    targets: list[str] = []
    fence = ""
    for line in text.splitlines():
        line = line.strip()
        if fence:
            if line.startswith(fence) and not line.strip(fence[0]):
                fence = ""
        elif opener := re.match(r"`{3,}(?=[^`]*$)|~{3,}", line):
            fence = opener.group()
        elif match := re.fullmatch(r"@(\S+)", line):
            targets.append(match.group(1))
    return targets


def _memory_extras(config: Path, claude_md_text: str | None, project_memory: list[Path],
                   skipped: list[str]) -> list[Component]:
    """Count the rules and the global CLAUDE.md imports that no other component covers."""
    from tokens import prose_tokens

    covered = [config / "CLAUDE.md", *project_memory]
    seen = {_resolve(path, Path(), skipped) for path in covered}

    rules = [f"rules/{path.name}" for path in _list_dir(config / "rules", skipped)
             if path.name.endswith(".md")]
    sources = [(rule, "rule", rule) for rule in rules]
    sources += [(f"import:{target}", "memory", target)
                for target in _import_targets(claude_md_text or "")]
    components: list[Component] = []
    for label, kind, raw in sources:
        resolved = _resolve(raw, config, skipped)
        if resolved is None:
            continue
        text = _read_bounded(config / Path(raw).expanduser(), skipped)
        if text is None or resolved in seen:
            continue
        seen.add(resolved)
        components.append(Component(label, kind, ALWAYS, prose_tokens(len(text.split()))))
    return components


def _newest_transcript(config: Path, skipped: list[str]) -> Path | None:
    candidates: list[tuple[float, Path]] = []
    for project in _list_dir(config / "projects", skipped):
        for path in _list_dir(project, skipped):
            if not path.name.endswith(".jsonl"):
                continue
            try:
                candidates.append((path.stat().st_mtime, path))
            except (FileNotFoundError, NotADirectoryError):
                pass  # vanished since the listing
            except (OSError, RuntimeError, ValueError):
                _record_skip(path, skipped)
    return max(candidates)[1] if candidates else None


def _session_start_words(line: str) -> int:
    """Count the words a transcript line adds to the context as SessionStart hook output."""
    try:
        record = json.loads(line)
    except (RuntimeError, ValueError):  # RecursionError on deep nesting
        return 0
    attachment = record.get("attachment") if isinstance(record, dict) else None
    if not isinstance(attachment, dict) or attachment.get("hookEvent") != "SessionStart":
        return 0
    content = attachment.get("content")
    parts = content if isinstance(content, list) else [content]
    return sum(len(part.split()) for part in parts if isinstance(part, str))


def _session_start_output(config: Path, skipped: list[str]) -> list[Component]:
    """Count the SessionStart hook output recorded in the newest transcript."""
    from tokens import prose_tokens

    path = _newest_transcript(config, skipped)
    file = _open_regular(path, MAX_TRANSCRIPT_BYTES, skipped) if path else None
    if file is None:
        return []
    words = size = 0
    try:
        with file:
            while line := file.readline(MAX_TRANSCRIPT_BYTES + 1):
                size += len(line)
                if size > MAX_TRANSCRIPT_BYTES:  # the file can grow after fstat
                    _record_skip(path, skipped)
                    return []
                words += _session_start_words(line.decode("utf-8"))
    except (OSError, RuntimeError, ValueError):
        _record_skip(path, skipped)
        return []
    if not words:
        return []
    return [Component("SessionStart hook output (newest session)", "hook-output", ALWAYS,
                      prose_tokens(words))]


def run(config: Path, mcp_tools: int, window: int | None = None,
        project_dir: Path | None = None) -> dict:
    from tokens import BOOT_PREFIX_BUDGET, mcp_name_tokens, prose_tokens

    global _input_bytes
    _input_bytes = 0
    components: list[Component] = []
    skipped: list[str] = []
    window_source = "--context-window"
    if window is None:
        window, window_source = _context_window(config, project_dir, skipped)
    claude_md_text = _read_bounded(config / "CLAUDE.md", skipped)
    if claude_md_text is not None:
        components.append(Component(
            "~/.claude/CLAUDE.md", "memory", ALWAYS, prose_tokens(len(claude_md_text.split()))))
    project_memory = _project_memory(config, skipped)
    for path in project_memory:
        label = path.relative_to(config / "projects").as_posix()
        components += _prose(label, "memory", ALWAYS, path, skipped)
    components += _memory_extras(config, claude_md_text, project_memory, skipped)
    components += _session_start_output(config, skipped)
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
        "totals": {**totals, "loaded_overhead": loaded},
        "window": window,
        "window_source": window_source,
        "pct_of_window": round(100 * loaded / window, 1) if window else None,
        "budget": BOOT_PREFIX_BUDGET,
        "over_budget": loaded > BOOT_PREFIX_BUDGET,
        "note": "token counts are estimates (word x 1.3, MCP name x 50); "
                "settings.json is read only for the model's window; "
                "a resumed or compacted session sums every SessionStart attachment",
        "skipped": skipped,
        "components": [vars(c) for c in components],
    }


def main() -> int:
    from claude_paths import config_dir

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config-dir", type=Path, default=config_dir())
    parser.add_argument("--mcp-tools", type=int, default=0,
                        help="count of live mcp__* tool names (the skill reads this from the session)")
    parser.add_argument("--context-window", type=int, default=None,
                        help="override; default follows the configured model "
                             "(ANTHROPIC_MODEL, then project and user settings)")
    parser.add_argument("--project-dir", type=Path, default=Path.cwd(),
                        help="project whose .claude settings can set the model "
                             "(default: the current folder)")
    args = parser.parse_args()
    json.dump(run(args.config_dir, args.mcp_tools, args.context_window, args.project_dir),
              sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
