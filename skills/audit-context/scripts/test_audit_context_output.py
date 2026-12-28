"""Tests for audit_context: the order of the keys, the source of the window and the budget."""

import importlib
import json
import sys
from pathlib import Path

import audit_context
import pytest
from test_audit_context import _LARGE, _MCP_TOOLS, _SMALL, _env, _run_main, _skill, _write_settings

_KEYS = [
    "audit",
    "totals",
    "window",
    "window_source",
    "pct_of_window",
    "budget",
    "over_budget",
    "note",
    "skipped",
    "components",
]


@pytest.mark.parametrize("window", [None, 500_000])
@pytest.mark.parametrize("is_empty", [True, False])
@pytest.mark.parametrize("is_cli", [False, True])
def test_output_starts_with_the_totals(tmp_path, monkeypatch, capsys, window, is_empty, is_cli):
    config, project, _ = _write_settings(tmp_path)
    if not is_empty:
        _skill(config / "skills", "foo", desc_words=4, body_words=100)
        (config / "CLAUDE.md").mkdir()  # an entry for `skipped`

    if is_cli:
        flags = [] if window is None else ["--context-window", str(window)]
        res = _run_main(monkeypatch, capsys, config, "--project-dir", str(project), *flags)
    else:
        res = audit_context.run(config, _MCP_TOOLS, window, project)

    assert list(res) == _KEYS


@pytest.mark.parametrize("window", [None, 500_000])
def test_note_says_the_counts_are_estimates(tmp_path, window):
    res = audit_context.run(tmp_path, _MCP_TOOLS, window)

    assert "token counts are estimates" in res["note"]


@pytest.mark.parametrize(
    "variable, contents, source, model",
    [
        # source: the index of the settings file that decides, or the text itself
        (_SMALL, [_env("opus")] * 3, "ANTHROPIC_MODEL", _SMALL),
        (_LARGE, [None, None, None], "ANTHROPIC_MODEL", _LARGE),
        ("", [{"model": _SMALL}, {"model": _LARGE}, {"model": "opus"}], 0, _SMALL),
        ("", [None, {"model": _LARGE}, {"model": _SMALL}], 1, _LARGE),
        ("", [{}, {"model": ""}, {"model": "opus[1m]"}], 2, "opus[1m]"),
        ("", [{"model": _LARGE}, None, _env(_SMALL)], 2, _SMALL),
        ("", [{"model": _SMALL}, _env(_LARGE), _env("opus")], 1, _LARGE),
        ("", [{**_env("opus"), "model": _LARGE}, None, None], 0, "opus"),
        ("my-gateway-model", [None, None, _env("opus")], "ANTHROPIC_MODEL", "my-gateway-model"),
        ("haiku", [None, None, {"model": "opus"}], "ANTHROPIC_MODEL", "haiku"),
        ("", [None, {"model": "my-gateway-model"}, {"model": "opus"}], 1, "my-gateway-model"),
        ("", [{"model": "opus"}, None, _env("sonnet")], 2, "sonnet"),
        ("", [{"ANTHROPIC_MODEL": _LARGE}, {"env": {"model": _LARGE}}, None], "default", None),
        ("", [None, None, None], "default", None),
    ],
)
@pytest.mark.parametrize("is_cli", [False, True])
def test_window_source_names_what_decides_the_model(
    tmp_path, monkeypatch, capsys, variable, contents, source, model, is_cli
):
    config, project, paths = _write_settings(tmp_path, *contents)
    monkeypatch.setenv("ANTHROPIC_MODEL", variable)

    if is_cli:
        res = _run_main(monkeypatch, capsys, config, "--project-dir", str(project))
    else:
        res = audit_context.run(config, _MCP_TOOLS, project_dir=project)

    name = str(paths[source]) if isinstance(source, int) else source
    assert res["window_source"] == f"{name} ({model or 'no model set'})"
    assert res["totals"]["loaded_overhead"] == 200_000
    assert res["budget"] == 50_000  # whatever the window of the model is
    assert res["over_budget"] is True


@pytest.mark.parametrize("variable, window", [("", 200_000), (_LARGE, 1_000_000)])
def test_window_source_without_a_project_dir(tmp_path, monkeypatch, variable, window):
    config, _, paths = _write_settings(tmp_path, None, None, {"model": _SMALL})
    monkeypatch.setenv("ANTHROPIC_MODEL", variable)

    res = audit_context.run(config, _MCP_TOOLS)

    source = f"ANTHROPIC_MODEL ({variable})" if variable else f"{paths[2]} ({_SMALL})"
    assert res["window_source"] == source
    assert res["window"] == window


@pytest.mark.parametrize("window", [0, 200_000, 1_000_000])
@pytest.mark.parametrize("is_cli", [False, True])
def test_window_source_is_the_flag_when_a_window_is_given(
    tmp_path, monkeypatch, capsys, window, is_cli
):
    config, project, _ = _write_settings(tmp_path, *[_env(_SMALL)] * 3)
    monkeypatch.setenv("ANTHROPIC_MODEL", _LARGE)

    if is_cli:
        flags = ["--context-window", str(window), "--project-dir", str(project)]
        res = _run_main(monkeypatch, capsys, config, *flags)
    else:
        res = audit_context.run(config, _MCP_TOOLS, window, project)

    assert res["window_source"] == "--context-window"
    assert res["window"] == window
    assert res["totals"]["loaded_overhead"] == 200_000
    assert res["over_budget"] is True  # also with a window of 0


def test_window_source_passes_over_an_unusable_settings_file(tmp_path, monkeypatch):
    config, project, paths = _write_settings(tmp_path, None, {"model": _SMALL}, {"model": _LARGE})
    paths[0].write_text("not json")
    monkeypatch.setenv("ANTHROPIC_MODEL", "")

    res = audit_context.run(config, _MCP_TOOLS, project_dir=project)

    assert res["skipped"] == [str(paths[0])]
    assert res["window_source"] == f"{paths[1]} ({_SMALL})"
    assert res["totals"]["loaded_overhead"] == 200_000
    assert res["over_budget"] is True  # a skipped file does not turn the check off


@pytest.mark.parametrize(
    "mcp_tools, words, total, is_over",
    [
        (0, 0, 0, False),
        (999, 0, 49_950, False),
        (1000, 0, 50_000, False),  # equal is not over
        (1000, 1, 50_001, True),
        (4000, 0, 200_000, True),
    ],
)
@pytest.mark.parametrize("window", [1000, 1_000_000])  # the budget does not follow the window
@pytest.mark.parametrize("is_cli", [False, True])
def test_over_budget_above_the_shared_limit(
    tmp_path, monkeypatch, capsys, mcp_tools, words, total, is_over, window, is_cli
):
    if words:
        (tmp_path / "CLAUDE.md").write_text(" ".join(["w"] * words))

    if is_cli:
        flags = ["--mcp-tools", str(mcp_tools), "--context-window", str(window)]
        res = _run_main(monkeypatch, capsys, tmp_path, *flags)
    else:
        res = audit_context.run(tmp_path, mcp_tools, window)

    assert res["totals"]["loaded_overhead"] == total
    assert res["budget"] == 50_000
    assert res["over_budget"] is is_over
    assert res["pct_of_window"] == round(100 * total / window, 1)  # can be more than 100


_AUTHORED = "---\nname: x\ndescription: d d d\n---\nbody"
_PLUGIN = "plugins/cache/official/p/1.0.0"
_HOOK_LINE = json.dumps({"attachment": {"hookEvent": "SessionStart", "content": "w w w"}})


@pytest.mark.parametrize(
    "mcp_tools, files, label",
    [
        (1000, {"rules/r.md": "w w w"}, "rules/r.md"),
        # 999 names: the import line in CLAUDE.md costs a token too
        (999, {"CLAUDE.md": "@a.md", "a.md": "w " * 40}, "import:a.md"),
        (1000, {"projects/q/CLAUDE.md": "w w w"}, "q/CLAUDE.md"),
        (1000, {"projects/q/memory/m.md": "w w w"}, "q/memory/m.md"),
        (1000, {"projects/q/s.jsonl": _HOOK_LINE}, "SessionStart hook output (newest session)"),
        (1000, {"skills/s/SKILL.md": _AUTHORED}, "skill:s"),
        (1000, {f"{_PLUGIN}/skills/s/SKILL.md": _AUTHORED}, "p:s"),
        (1000, {f"{_PLUGIN}/commands/c.md": _AUTHORED}, "p:c"),
    ],
)
def test_every_loaded_component_counts_against_the_budget(tmp_path, mcp_tools, files, label):
    installed = json.dumps({"plugins": {"p@official": [{"version": "1.0.0"}]}})
    for name, text in {**files, "plugins/installed_plugins.json": installed}.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    res = audit_context.run(tmp_path, mcp_tools)

    tokens = {c["label"]: c["tokens"] for c in res["components"]}
    assert res["totals"]["loaded_overhead"] - tokens[label] <= 50_000  # only this one exceeds it
    assert res["over_budget"] is True


def test_on_demand_tokens_do_not_count_against_the_budget(tmp_path):
    _skill(tmp_path / "skills", "foo", desc_words=4, body_words=60_000)

    res = audit_context.run(tmp_path, mcp_tools=0)

    assert res["totals"]["on_demand"] > res["budget"]
    assert res["over_budget"] is False


def test_hidden_tax_counts_against_the_budget(tmp_path):
    agents = tmp_path / "plugins" / "cache" / "official" / "p" / "1.0.0" / "agents"
    agents.mkdir(parents=True)
    (agents / "a.md").write_text("---\nname: a\ndescription: d d d\n---\nbody body")
    (tmp_path / "plugins" / "installed_plugins.json").write_text(
        json.dumps({"plugins": {"p@official": [{"version": "1.0.0"}]}})
    )

    res = audit_context.run(tmp_path, mcp_tools=1000)

    assert res["totals"]["always_loaded"] == 50_000  # at the limit without the hidden tax
    assert res["over_budget"] is True


@pytest.fixture
def set_shared_budget(monkeypatch):
    """Change the limit in lib/tokens.py and load the audit again, as a new process does."""
    path = Path(__file__).resolve().parents[3] / "lib" / "tokens.py"
    shared = next(
        module
        for module in list(sys.modules.values())
        if getattr(module, "__file__", None) and Path(module.__file__).resolve() == path
    )

    def change(limit: int) -> None:
        monkeypatch.setattr(shared, "BOOT_PREFIX_BUDGET", limit)
        importlib.reload(audit_context)

    yield change
    monkeypatch.undo()
    importlib.reload(audit_context)


@pytest.mark.parametrize("limit, is_over", [(499, True), (500, False)])
def test_budget_follows_the_shared_limit(tmp_path, set_shared_budget, limit, is_over):
    set_shared_budget(limit)

    res = audit_context.run(tmp_path, mcp_tools=10)

    assert res["totals"]["loaded_overhead"] == 500
    assert res["budget"] == limit
    assert res["over_budget"] is is_over
