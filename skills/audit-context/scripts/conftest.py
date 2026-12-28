"""pytest config: put this scripts/ dir on sys.path so tests can import the modules."""

import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))


@pytest.fixture(autouse=True)
def _no_model_in_the_environment(monkeypatch):
    """The model of the developer's own session must not decide a test."""
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
