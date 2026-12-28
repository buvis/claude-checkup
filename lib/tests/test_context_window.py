"""Tests for the rule that picks the configured model and maps it to its context window."""

import pytest
from context_window import configured_model, listing_base, model_window

ALIASES = ["opus", "sonnet", "haiku", "fable", "opusplan", "best"]
OLDER_IDS = [
    "claude-opus-4-5",
    "claude-opus-4-6",
    "claude-sonnet-4-5",
    "claude-sonnet-4-6",
    "claude-haiku-4-5",
]
OLDER_IDS_WITH_DATE = [f"{model}-20251001" for model in OLDER_IDS] + ["claude-opus-4-6-20260115"]
# The last three are near an older id, but are not one with or without a date.
OTHER_CLAUDE_IDS = [
    "claude-opus-5",
    "claude-sonnet-5-20260301",
    "claude-opus-4-50",
    "claude-haiku-4-5-fast",
    "claude-sonnet-4",
]
# Most contain an alias, an older id or "claude" without being one.
CUSTOM_NAMES = [
    "my-gateway-model",
    "my-opus",
    "opus-custom",
    "bestmodel",
    "claudette",
    "proxy/claude-opus-4-5",
]


def _with_1m(models):
    return [f"{model}[1m]" for model in models]


# (row, model texts, window, listing base)
ROWS = [
    ("no-model", [None], 400_000, 3_000_000),
    ("alias", ALIASES + _with_1m(ALIASES), 400_000, 3_000_000),
    ("older-id", OLDER_IDS + OLDER_IDS_WITH_DATE, 200_000, 800_000),
    ("older-id-1m", _with_1m(OLDER_IDS + OLDER_IDS_WITH_DATE), 1_000_000, 4_000_000),
    ("other-claude-id", OTHER_CLAUDE_IDS + _with_1m(OTHER_CLAUDE_IDS), 400_000, 3_000_000),
    ("custom-name", CUSTOM_NAMES, 1_000_000, 3_000_000),
]


@pytest.fixture(autouse=True)
def _no_model_in_environment(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)


@pytest.mark.parametrize(
    ("model", "window"),
    [
        pytest.param(model, window, id=f"{row}:{model}")
        for row, models, window, _ in ROWS
        for model in models
    ],
)
def test_model_window_matches_the_client(model, window):
    assert model_window(model) == window


@pytest.mark.parametrize(
    ("model", "base"),
    [
        pytest.param(model, base, id=f"{row}:{model}")
        for row, models, _, base in ROWS
        for model in models
    ],
)
def test_listing_base_matches_the_client(model, base):
    assert listing_base(model) == base


# Paths are not in alphabetical order, so only the given order gives the right answer.
@pytest.mark.parametrize(
    ("environment", "settings", "expected"),
    [
        pytest.param(
            "haiku",
            [("/z/a.json", {"env": {"ANTHROPIC_MODEL": "sonnet"}, "model": "opus"})],
            ("haiku", "ANTHROPIC_MODEL (haiku)"),
            id="environment-wins-over-settings",
        ),
        pytest.param(
            None,
            [
                ("/z/first.json", {"model": "opus"}),
                ("/m/second.json", {"model": "haiku"}),
                ("/a/last.json", {"env": {"ANTHROPIC_MODEL": "claude-opus-4-5"}}),
            ],
            ("claude-opus-4-5", "/a/last.json (claude-opus-4-5)"),
            id="env-of-last-file-wins-over-model-of-first",
        ),
        pytest.param(
            None,
            [
                ("/z/first.json", {"env": {"OTHER": "x"}}),
                ("/m/second.json", {"env": {"ANTHROPIC_MODEL": "sonnet[1m]"}}),
                ("/a/last.json", {"env": {"ANTHROPIC_MODEL": "best"}}),
            ],
            ("sonnet[1m]", "/m/second.json (sonnet[1m])"),
            id="first-env-in-reading-order",
        ),
        pytest.param(
            None,
            [
                ("/z/first.json", {"permissions": {}}),
                ("/m/second.json", {"model": "opusplan"}),
                ("/a/last.json", {"model": "my-gateway-model"}),
            ],
            ("opusplan", "/m/second.json (opusplan)"),
            id="first-model-in-reading-order",
        ),
        pytest.param(
            None,
            [("/z/first.json", {}), ("/a/last.json", {"env": {}})],
            (None, "default (no model set)"),
            id="files-without-a-model",
        ),
        pytest.param(None, [], (None, "default (no model set)"), id="no-settings-files"),
    ],
)
def test_model_is_taken_from_the_first_source_that_sets_it(
    monkeypatch, environment, settings, expected
):
    if environment is not None:
        monkeypatch.setenv("ANTHROPIC_MODEL", environment)

    assert configured_model(settings) == expected


def test_environment_model_is_read_on_each_call(monkeypatch):
    settings = [("/z/first.json", {"model": "opus"})]

    monkeypatch.setenv("ANTHROPIC_MODEL", "best")
    assert configured_model(settings) == ("best", "ANTHROPIC_MODEL (best)")

    monkeypatch.delenv("ANTHROPIC_MODEL")
    assert configured_model(settings) == ("opus", "/z/first.json (opus)")


def test_empty_environment_model_falls_through_to_settings(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_MODEL", "")

    assert configured_model([("/z/first.json", {"model": "fable"})]) == (
        "fable",
        "/z/first.json (fable)",
    )


@pytest.mark.parametrize("ignored", ["", None, 5, True, ["opus"], {"name": "opus"}])
def test_value_that_is_not_a_non_empty_text_is_ignored(ignored):
    bad_env = ("/z/env.json", {"env": {"ANTHROPIC_MODEL": ignored}})
    bad_model = ("/m/model.json", {"model": ignored})
    good_model = ("/a/good.json", {"model": "sonnet"})
    good_env = ("/b/good.json", {"env": {"ANTHROPIC_MODEL": "haiku"}})

    assert configured_model([bad_env, bad_model]) == (None, "default (no model set)")
    assert configured_model([bad_env, bad_model, good_model]) == ("sonnet", "/a/good.json (sonnet)")
    assert configured_model([bad_env, good_model, good_env]) == ("haiku", "/b/good.json (haiku)")
