"""Tests for the single token-estimation heuristic shared across audits."""

import importlib.util
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
import tokens
from tokens import (
    config_tokens,
    mcp_name_tokens,
    mcp_schema_tokens,
    prose_tokens,
)

SKILLS = Path(__file__).resolve().parents[2] / "skills"


def _load_script(monkeypatch, skill, name):
    """Execute a fresh copy of a skill script, leaving sys.path and sys.modules as found."""
    module_name = f"_boot_budget_{name}"
    path = SKILLS / skill / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setitem(sys.modules, module_name, module)
    spec.loader.exec_module(module)
    return module


def _write_first_turn(monkeypatch, tmp_path, context):
    """Point the scripts at a temporary config dir with one session of `context` boot tokens."""
    config = (tmp_path / "config").resolve()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(config))
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    usage = {
        "input_tokens": context - 3_000,
        "cache_read_input_tokens": 1_000,
        "cache_creation_input_tokens": 2_000,
        "output_tokens": 7,
    }
    row = {
        "type": "assistant",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "message": {"id": "msg_1", "model": "claude-sonnet", "usage": usage},
    }
    project = config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(config))
    project.mkdir(parents=True)
    (project / "session-1.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")


def test_prose_uses_word_ratio():
    assert prose_tokens(100) == 130
    assert prose_tokens(1000) == 1300
    assert prose_tokens(3) == 4
    assert prose_tokens(0) == 0


def test_config_uses_char_ratio():
    assert config_tokens(400) == 100
    assert config_tokens(4000) == 1000
    assert config_tokens(7) == 2
    assert config_tokens(0) == 0


def test_mcp_name_and_schema_costs_differ_by_order_of_magnitude():
    assert mcp_name_tokens(10) == 500
    assert mcp_schema_tokens(10) == 5000
    assert mcp_name_tokens(3) == 150
    assert mcp_schema_tokens(3) == 1500
    assert mcp_schema_tokens(1) == 10 * mcp_name_tokens(1)


def test_boot_prefix_budget_is_fifty_thousand_tokens():
    assert tokens.BOOT_PREFIX_BUDGET == 50_000


# The changed values fail a script that keeps its own 50,000 literal.
@pytest.mark.parametrize("budget", [50_000, 41_234, 67_890])
def test_prefix_and_spend_use_the_shared_boot_budget(monkeypatch, tmp_path, capsys, budget):
    monkeypatch.setattr(tokens, "BOOT_PREFIX_BUDGET", budget)
    median = budget + 1
    _write_first_turn(monkeypatch, tmp_path, median)

    prefix = _load_script(monkeypatch, "audit-prefix", "audit_prefix")
    spend = _load_script(monkeypatch, "audit-spend", "audit_spend")

    assert prefix.DEFAULT_BUDGET == budget
    assert spend.DEFAULT_BUDGET_PREFIX == budget

    # No budget flag: the reports show the defaults that the flags really use.
    history = tmp_path / "prefix-history.jsonl"
    assert prefix.main(["--skip-probe", "--json-only", "--history", str(history)]) == 0
    assert json.loads(capsys.readouterr().out)["budget"] == budget

    assert spend.main(["--json-only"]) == 0
    titles = [finding["title"] for finding in json.loads(capsys.readouterr().out)["findings"]]
    assert f"boot prefix median {median} exceeds budget {budget}" in titles
