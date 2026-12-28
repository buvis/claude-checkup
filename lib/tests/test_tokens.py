"""Tests for the single token-estimation heuristic shared across audits."""

import importlib.util
import sys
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


def test_prose_uses_word_ratio():
    assert prose_tokens(100) == 130
    assert prose_tokens(0) == 0


def test_config_uses_char_ratio():
    assert config_tokens(400) == 100
    assert config_tokens(0) == 0


def test_mcp_name_and_schema_costs_differ_by_order_of_magnitude():
    assert mcp_name_tokens(10) == 500
    assert mcp_schema_tokens(10) == 5000
    assert mcp_schema_tokens(1) == 10 * mcp_name_tokens(1)


def test_boot_prefix_budget_is_fifty_thousand_tokens():
    assert tokens.BOOT_PREFIX_BUDGET == 50_000


# The changed values fail a script that keeps its own 50,000 literal.
@pytest.mark.parametrize("budget", [50_000, 41_234, 67_890])
def test_prefix_and_spend_use_the_shared_boot_budget(monkeypatch, budget):
    monkeypatch.setattr(tokens, "BOOT_PREFIX_BUDGET", budget)

    prefix = _load_script(monkeypatch, "audit-prefix", "audit_prefix")
    spend = _load_script(monkeypatch, "audit-spend", "audit_spend")

    assert prefix.DEFAULT_BUDGET == budget
    assert spend.DEFAULT_BUDGET_PREFIX == budget
