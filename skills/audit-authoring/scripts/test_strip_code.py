"""Tests for validate_skill: a TODO inside a code fence is quoted, one outside it is not."""

import pytest
import validate_skill


@pytest.mark.parametrize("body, warns", [
    ("````\n```\nTODO\n```\n````", False),
    ("`~~~`\nTODO\n`~~~`", True),
    ("1) ```\n   x\n   ```\nTODO\n```\n```", True),
    ("~~~~\nTODO\n~~~", True),
], ids=["nested-fence", "inline-marks", "paren-list-fence", "short-tilde-closer"])
def test_todo_counts_only_outside_fences(body, warns):
    assert ("TODO" in validate_skill._strip_code(body)) is warns
