"""Tests for the time typed_fields takes on long input."""

from time import perf_counter

import pytest
from frontmatter import typed_fields
from test_frontmatter import _doc

# Large enough that one quadratic scan takes well over the 2 second limit.
GAP = f"a{' ' * 300_000}b"
REPEATS = 300_000


@pytest.mark.parametrize(
    "lines, expected",
    [
        pytest.param(["tags:", f"  - {GAP}"], ({"tags": [GAP], "last": "end"}, []), id="list-item"),
        pytest.param(["name: alpha", GAP], (None, []), id="stray-line"),
        pytest.param(["name: one", f"  {GAP}"], ({"last": "end"}, ["name"]), id="wrapped-plain"),
        pytest.param([f"name: [{GAP}]"], ({"last": "end"}, ["name"]), id="flow-value"),
        pytest.param([f'name: "{GAP}"'], ({"name": GAP, "last": "end"}, []), id="quoted"),
        pytest.param(["name: [" + "'a', " * REPEATS + "b]"], ({"last": "end"}, ["name"]), id="closed-flow-of-quotes"),
        pytest.param(["name: [" + ', "a' * REPEATS], ({"last": "end"}, ["name"]), id="unclosed-flow-of-quotes"),
    ],
)
def test_typed_reads_long_values_in_linear_time(lines, expected):
    text = _doc(*lines, "last: end")
    start = perf_counter()
    result = typed_fields(text)
    assert perf_counter() - start < 2
    # A plain bool: pytest would take minutes to diff values of this length.
    matches = result == expected
    assert matches
