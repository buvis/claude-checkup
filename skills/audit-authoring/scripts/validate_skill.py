#!/usr/bin/env python3
"""
Validate a Claude Code skill directory.

Checks SKILL.md structure, frontmatter fields, naming conventions,
and resource organization.

Usage:
    validate_skill.py <path/to/skill-folder>
"""

from __future__ import annotations

import errno
import re
import sys
from pathlib import Path

# Bootstrap the shared lib onto sys.path. Fail loud if it is missing.
_LIB = Path(__file__).resolve().parents[3] / "lib"
if not _LIB.is_dir():
    sys.exit(f"claude-checkup: shared lib not found at {_LIB}")
if str(_LIB) not in sys.path:
    sys.path.insert(0, str(_LIB))

from frontmatter import DOCUMENT, typed_fields

MAX_SKILL_NAME_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 1024
RECOMMENDED_DESCRIPTION_LENGTH = 250
MAX_SKILL_MD_LINES = 500
MISSING_ERRNOS = {errno.ENOENT, errno.ENOTDIR, errno.ELOOP, errno.ENAMETOOLONG}

# All fields recognized by Claude Code or the Agent Skills open standard
ALLOWED_FIELDS = {
    # Core
    "name",
    "description",
    # Invocation control
    "disable-model-invocation",
    "user-invocable",
    # Execution control
    "allowed-tools",
    "model",
    "effort",
    "context",
    "agent",
    # Scoping
    "paths",
    "argument-hint",
    # Advanced
    "hooks",
    "shell",
    # Open standard
    "license",
    "compatibility",
    "metadata",
}

EFFORT_VALUES = {"low", "medium", "high", "max"}
SHELL_VALUES = {"bash", "powershell"}


def _read_skill_md(skill_md: Path, errors: list[str]) -> str | None:
    try:
        return skill_md.read_text(encoding="utf-8")
    except FileNotFoundError:
        errors.append("SKILL.md not found")
    except (OSError, UnicodeDecodeError):
        errors.append("SKILL.md could not be read as UTF-8")
    return None


def _parse_frontmatter(
    content: str, errors: list[str], warnings: list[str]
) -> tuple[dict, list[str], int] | None:
    """Return (frontmatter, complex keys, body start), or None if unusable."""
    # Check frontmatter exists
    if not content.startswith("---"):
        errors.append("No YAML frontmatter found (must start with ---)")
        return None

    match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
    if not match:
        errors.append("Invalid frontmatter format (missing closing ---)")
        return None

    frontmatter, complex_keys = typed_fields(content)
    if frontmatter is None:
        errors.append("Frontmatter must be a YAML dictionary")
        return None

    if complex_keys:
        shown = ["<whole block>" if k == DOCUMENT else k for k in complex_keys]
        warnings.append(
            f"frontmatter too complex for the built-in parser: {', '.join(shown)}"
        )

    # Check for unexpected fields
    keys = set(frontmatter) | (set(complex_keys) - {DOCUMENT})
    unexpected_keys = keys - ALLOWED_FIELDS
    if unexpected_keys:
        errors.append(
            f"Unknown frontmatter field(s): {', '.join(sorted(unexpected_keys))}. "
            f"Allowed: {', '.join(sorted(ALLOWED_FIELDS))}"
        )

    return frontmatter, complex_keys, match.end()


def _check_name(
    frontmatter: dict, skill_path: Path, errors: list[str], warnings: list[str]
) -> None:
    name = frontmatter.get("name", "")
    if not name:
        return
    if not isinstance(name, str):
        errors.append(f"name must be a string, got {type(name).__name__}")
        return

    name = name.strip()
    if not re.match(r"^[a-z0-9-]+$", name):
        errors.append(
            f"name '{name}' must be hyphen-case "
            "(lowercase letters, digits, and hyphens only)"
        )
    elif name.startswith("-") or name.endswith("-") or "--" in name:
        errors.append(
            f"name '{name}' cannot start/end with hyphen "
            "or contain consecutive hyphens"
        )
    if len(name) > MAX_SKILL_NAME_LENGTH:
        errors.append(
            f"name is too long ({len(name)} chars, max {MAX_SKILL_NAME_LENGTH})"
        )
    if name != skill_path.name:
        warnings.append(
            f"name '{name}' does not match directory name '{skill_path.name}'"
        )


def _check_description(
    frontmatter: dict,
    complex_keys: list[str],
    errors: list[str],
    warnings: list[str],
) -> None:
    description = frontmatter.get("description", "")
    if not description:
        # A description the parser could not read is not a missing one.
        if not {"description", DOCUMENT} & set(complex_keys):
            warnings.append(
                "Missing description - this is the primary trigger mechanism"
            )
    elif not isinstance(description, str):
        errors.append(f"description must be a string, got {type(description).__name__}")
    else:
        description = description.strip()
        if len(description) > MAX_DESCRIPTION_LENGTH:
            errors.append(
                f"description is too long ({len(description)} chars, max {MAX_DESCRIPTION_LENGTH})"
            )
        elif len(description) > RECOMMENDED_DESCRIPTION_LENGTH:
            warnings.append(
                f"description is {len(description)} chars; "
                f"only first {RECOMMENDED_DESCRIPTION_LENGTH} are visible in context listing"
            )
        if description.startswith("TODO"):
            errors.append("description still contains TODO placeholder")


def _check_typed_fields(frontmatter: dict, errors: list[str]) -> None:
    # Validate boolean fields
    for field in ("disable-model-invocation", "user-invocable"):
        value = frontmatter.get(field)
        if value is not None and not isinstance(value, bool):
            errors.append(f"{field} must be a boolean, got {type(value).__name__}")

    # Validate effort
    effort = frontmatter.get("effort")
    if effort is not None:
        if not isinstance(effort, str) or effort not in EFFORT_VALUES:
            errors.append(f"effort must be one of {sorted(EFFORT_VALUES)}, got '{effort}'")

    # Validate context
    context = frontmatter.get("context")
    if context is not None and context != "fork":
        errors.append(f"context must be 'fork', got '{context}'")

    # Validate shell
    shell = frontmatter.get("shell")
    if shell is not None:
        if not isinstance(shell, str) or shell not in SHELL_VALUES:
            errors.append(f"shell must be one of {sorted(SHELL_VALUES)}, got '{shell}'")

    # Validate allowed-tools
    allowed_tools = frontmatter.get("allowed-tools")
    if allowed_tools is not None:
        if not isinstance(allowed_tools, (str, list)):
            errors.append(
                f"allowed-tools must be a string or list, got {type(allowed_tools).__name__}"
            )

    # Validate paths
    paths = frontmatter.get("paths")
    if paths is not None:
        if not isinstance(paths, (str, list)):
            errors.append(f"paths must be a string or list, got {type(paths).__name__}")


# A fence opens at a line start and closes on the same character, at least as long.
_FENCED_BLOCK = re.compile(
    r"^[ \t>]*(?:(?:[-*+]|\d+[.)])[ \t]+)?(?:(`{3,})[^`\n]*|(~{3,})(?!~)[^\n]*)\n"
    r"(?:.*?\n)??[ \t>]*(?:\1`*|\2~*)[ \t]*$",
    flags=re.DOTALL | re.MULTILINE,
)


def _strip_code(text: str) -> str:
    scannable = _FENCED_BLOCK.sub("", text)
    scannable = re.sub(r"``[^`\n]+``", "", scannable)
    scannable = re.sub(r"`[^`\n]+`", "", scannable)
    return scannable


def _check_body(content: str, body_start: int, warnings: list[str]) -> None:
    body = content[body_start:].strip()
    if not body:
        warnings.append("SKILL.md body is empty - add instructions")
    elif "TODO" in _strip_code(body):
        warnings.append("SKILL.md body still contains TODO placeholders")

    # Check line count
    line_count = content.count("\n") + 1
    if line_count > MAX_SKILL_MD_LINES:
        warnings.append(
            f"SKILL.md is {line_count} lines (recommended max {MAX_SKILL_MD_LINES}). "
            "Consider splitting content into references/"
        )


def _check_references(content: str, skill_path: Path, errors: list[str], warnings: list[str]) -> None:
    # Skip inline code spans and fenced blocks so that examples like
    # `[Author, Date](URL)` are not treated as links
    scannable = _strip_code(content)
    ref_pattern = re.compile(r"\[.*?\]\(((?!https?://)[^)]+)\)")
    for ref_match in ref_pattern.finditer(scannable):
        ref_path = ref_match.group(1)
        try:
            # stat, not exists(): newer Pythons make exists() hide a denied lookup.
            (skill_path / ref_path).stat()
        except OSError as exc:
            # A target that cannot be checked is not known to be broken.
            if exc.errno in MISSING_ERRNOS:
                errors.append(f"Broken reference: [{ref_path}] - file not found")
            else:
                warnings.append(f"Reference could not be checked: [{ref_path}] - {exc.strerror}")
        except ValueError:  # a null byte names no file
            errors.append(f"Broken reference: [{ref_path}] - file not found")


def _check_resource_dirs(skill_path: Path, warnings: list[str]) -> None:
    for resource_dir in ("scripts", "references", "assets"):
        dir_path = skill_path / resource_dir
        try:
            if dir_path.is_dir() and not any(dir_path.iterdir()):
                warnings.append(f"{resource_dir}/ is empty - add content or remove it")
        except OSError as exc:
            warnings.append(f"{resource_dir}/ could not be read: {exc.strerror}")


def validate_skill(skill_path: Path) -> tuple[list[str], list[str]]:
    """Validate a skill directory. Returns (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []

    content = _read_skill_md(skill_path / "SKILL.md", errors)
    if content is None:
        return errors, warnings

    parsed = _parse_frontmatter(content, errors, warnings)
    if parsed is None:
        return errors, warnings
    frontmatter, complex_keys, body_start = parsed

    _check_name(frontmatter, skill_path, errors, warnings)
    _check_description(frontmatter, complex_keys, errors, warnings)
    _check_typed_fields(frontmatter, errors)
    _check_body(content, body_start, warnings)
    _check_references(content, skill_path, errors, warnings)
    _check_resource_dirs(skill_path, warnings)

    return errors, warnings


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: validate_skill.py <path/to/skill-folder>")
        sys.exit(1)

    skill_path = Path(sys.argv[1]).resolve()

    if not skill_path.exists():
        print(f"[ERROR] Path not found: {skill_path}")
        sys.exit(1)

    if not skill_path.is_dir():
        print(f"[ERROR] Path is not a directory: {skill_path}")
        sys.exit(1)

    print(f"Validating skill: {skill_path.name}\n")

    errors, warnings = validate_skill(skill_path)

    for warning in warnings:
        print(f"[WARN] {warning}")

    for error in errors:
        print(f"[ERROR] {error}")

    if not errors and not warnings:
        print("[OK] Skill is valid!")
    elif not errors:
        print(f"\n[OK] Valid with {len(warnings)} warning(s)")
    else:
        print(f"\n[FAIL] {len(errors)} error(s), {len(warnings)} warning(s)")

    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
