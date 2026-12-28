"""The text and the size of the skill listing that the client gives to the model."""

from __future__ import annotations

_TEXT_LIMIT = 1536  # characters of one skill
_BUILT_IN_SIZE = 6300  # characters of the built-in skills (estimate)


def listed_text(values: dict, too_complex: list[str]) -> str | None:
    """The listed text of a skill, from its `typed_fields`; None if it is hidden."""
    hiding = str(values.get("disable-model-invocation")).lower()
    if hiding in ("true", "yes", "on", "1"):
        return None
    if "paths" in values or "paths" in too_complex:
        return None
    description, when = values.get("description"), values.get("when_to_use")
    if not isinstance(description, str):
        return ""
    if isinstance(when, str) and when:
        description = f"{description} - {when}"
    return description[:_TEXT_LIMIT]


def listing_size(skills: list[tuple[str, str]]) -> int:
    """Characters that the (name, text) pairs and the built-in skills use."""
    # Each skill adds 3 characters to its name, and 2 more if it has a text.
    return _BUILT_IN_SIZE + sum(
        len(name) + 3 + (len(text) + 2 if text else 0) for name, text in skills
    )
