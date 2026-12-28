"""The single rule that picks the configured model and maps it to the client's limits."""

from __future__ import annotations

import os
import re

ALIASES = {"opus", "sonnet", "haiku", "fable", "opusplan", "best"}
# An older model id, with an optional -YYYYMMDD date and an optional [1m] suffix (group 1).
OLDER_ID = re.compile(r"claude-(?:opus-4-[56]|sonnet-4-[56]|haiku-4-5)(?:-[0-9]{8})?(\[1m\])?")


def configured_model(settings: list[tuple[str, dict]]) -> tuple[str | None, str]:
    """Return the model and its source, from (path, content) pairs in reading order.

    The environment wins, then the first `env.ANTHROPIC_MODEL`, then the first `model`.
    """
    candidates = [("ANTHROPIC_MODEL", os.environ.get("ANTHROPIC_MODEL"))]
    for path, content in settings:
        env = content.get("env")
        if isinstance(env, dict):
            candidates.append((path, env.get("ANTHROPIC_MODEL")))
    candidates += [(path, content.get("model")) for path, content in settings]

    for source, model in candidates:
        if isinstance(model, str) and model:
            return model, f"{source} ({model})"
    return None, "default (no model set)"


def model_window(model: str | None) -> int:
    """Return the context window in tokens."""
    if model is None:
        return 400_000
    older = OLDER_ID.fullmatch(model)
    if older:
        return 1_000_000 if older[1] else 200_000
    if model.startswith("claude-") or model.removesuffix("[1m]") in ALIASES:
        return 400_000
    return 1_000_000  # a custom name


def listing_base(model: str | None) -> int:
    """Return the base size that the client uses for the listing budget."""
    if model is not None and OLDER_ID.fullmatch(model):
        return model_window(model) * 4
    return 3_000_000
