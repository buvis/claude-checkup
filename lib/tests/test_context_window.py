"""Tests for the rule that picks the configured model and maps it to its context window."""

import random
from datetime import date, timedelta
from uuid import uuid4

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
# The date form is -YYYYMMDD: four or nine digits are not a date.
OLDER_IDS_WITH_MALFORMED_DATE = [
    f"{model}-{digits}" for model in OLDER_IDS for digits in ("2025", "202510011")
]
# All after the first two are near an older id, but are not one with or without a date.
OTHER_CLAUDE_IDS = [
    "claude-opus-5",
    "claude-sonnet-5-20260301",
    "claude-opus-4-50",
    "claude-haiku-4-5-fast",
    "claude-sonnet-4",
    *OLDER_IDS_WITH_MALFORMED_DATE,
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
    ("custom-name", CUSTOM_NAMES + _with_1m(CUSTOM_NAMES), 1_000_000, 3_000_000),
]


def _random_date_suffixes(count):
    first = date(2024, 1, 1)
    days = random.sample(range(5 * 365), count)
    return [f"{first + timedelta(days=day):%Y%m%d}" for day in days]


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


# The names in the next two tests are made at run time, so no fixed list of names can pass.
@pytest.mark.parametrize("older_id", OLDER_IDS)
def test_older_id_with_any_date_keeps_the_older_limits(older_id):
    for suffix in _random_date_suffixes(5):
        dated = f"{older_id}-{suffix}"

        assert (dated, model_window(dated), listing_base(dated)) == (dated, 200_000, 800_000)
        assert (dated, model_window(f"{dated}[1m]"), listing_base(f"{dated}[1m]")) == (
            dated,
            1_000_000,
            4_000_000,
        )


@pytest.mark.parametrize("suffix", ["", "[1m]"])
def test_unknown_name_gets_the_custom_model_limits(suffix):
    name = f"gw-{uuid4().hex}{suffix}"

    assert (name, model_window(name), listing_base(name)) == (name, 1_000_000, 3_000_000)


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
            [("/a", {"env": {"ANTHROPIC_MODEL": "sonnet"}, "model": "opus"})],
            ("sonnet", "/a (sonnet)"),
            id="env-wins-over-model-in-the-same-file",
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


@pytest.mark.parametrize("files_before", [3, 7])
@pytest.mark.parametrize("content", [{"model": "haiku"}, {"env": {"ANTHROPIC_MODEL": "haiku"}}])
def test_model_is_found_after_any_number_of_files_without_one(files_before, content):
    settings = [(f"/z/{number}.json", {}) for number in range(files_before)]

    assert configured_model([*settings, ("/a/last.json", content)]) == (
        "haiku",
        "/a/last.json (haiku)",
    )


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


@pytest.mark.parametrize("env", [None, [], "x", 5])
def test_env_that_is_not_an_object_is_ignored(env):
    bad_env = ("/z/first.json", {"env": env, "model": "opus"})
    good_env = ("/a/last.json", {"env": {"ANTHROPIC_MODEL": "haiku"}})

    assert configured_model([bad_env]) == ("opus", "/z/first.json (opus)")
    assert configured_model([bad_env, good_env]) == ("haiku", "/a/last.json (haiku)")
