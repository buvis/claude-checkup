"""pytest config: put this scripts/ dir on sys.path so tests can import the modules."""

import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from test_frictions_fixtures import Sandbox, make_sandbox


@pytest.fixture
def box(tmp_path: Path, monkeypatch, capsys) -> Sandbox:
    return make_sandbox(tmp_path, monkeypatch, capsys)
