"""Tests for the skipped-input rule and the full-audit Step 5 verdict."""

import re
from pathlib import Path

import pytest
from test_cleanup_contract import heading_lines, normalize, split_blocks

ROOT = Path(__file__).resolve().parents[2]
CONVENTIONS = ROOT / "reference" / "conventions.md"
SKILL = ROOT / "skills" / "audit-claude-config" / "SKILL.md"
CLEAN = "setup is clean"


def shared_rule():
    lines = heading_lines(CONVENTIONS, "## Skipped-input contract")
    return normalize(" ".join(lines)).strip().lower()


def step_5_blocks():
    return split_blocks(heading_lines(SKILL, "## Step 5:"))


def clean_index():
    found = [i for i, block in enumerate(step_5_blocks()) if CLEAN in block]
    assert len(found) == 1
    return found[0]


def conditions_above_clean(*patterns):
    """Step 5 blocks above the clean verdict that match every pattern."""
    return [
        block
        for block in step_5_blocks()[: clean_index()]
        if all(re.search(pattern, block) for pattern in patterns)
    ]


@pytest.mark.parametrize(
    "pattern",
    [
        r"exists but cannot be read or parsed is reported",
        r"never silently dropped",
        r"as a finding where the script emits findings",
        r"as a `skipped` entry \(or count\) in the report",
        r"missing files are not findings",
    ],
    ids=["unreadable_reported", "never_dropped", "finding", "skipped", "missing"],
)
def test_shared_rule_reports_unreadable_inputs_and_ignores_missing_ones(pattern):
    assert re.search(pattern, shared_rule())


@pytest.mark.parametrize(
    "patterns",
    [
        (r"\bany audit\b", r"\bhigh finding", r"high findings remain"),
        (
            r"`audit-config` `scanned\.skipped`",
            r"\bnot empty\b",
            r"\bnot read\b",
            r"name each entry",
            r"\breason\b",
        ),
        (
            r"`audit-context` `skipped`",
            r"\bnot empty\b",
            r"\bnot read\b",
            r"name each entry",
        ),
        (
            r"`audit-sessions` `scanned\.sessions_unparseable`",
            r"\bgreater than 0\b",
            r"\bnot read\b",
            r"name the sampled paths",
            r"`unparseable_session`",
            r"\bcount of the rest\b",
        ),
        (
            r"`audit-spend` `scanned\.unparseable_lines`",
            r"`scanned\.invalid_usage_rows`",
            r"\bgreater than 0\b",
            r"`scanned\.unreadable_files`",
            r"\bnot empty\b",
            r"\bincomplete\b",
        ),
        (
            r"`audit-frictions` `scanned\.unparseable_lines`",
            r"\bgreater than 0\b",
            r"`scanned\.unreadable_files`",
            r"\bnot empty\b",
            r"\bincomplete\b",
            r"\bgive the counts\b",
        ),
        (
            r"`audit-tombstones`",
            r"`tombstone check incomplete`",
            r"\bcheck is incomplete\b",
            r"\bname each\b",
        ),
    ],
    ids=[
        "high_finding",
        "config_skipped",
        "context_skipped",
        "sessions_unparseable",
        "spend",
        "frictions",
        "tombstones",
    ],
)
def test_step_5_condition_is_stated_above_the_clean_verdict(patterns):
    assert conditions_above_clean(*patterns)


def test_step_5_prints_clean_only_when_no_line_above_matches():
    verdict = step_5_blocks()[clean_index()]
    assert re.search(r"only if none of the lines above matches", verdict)
    text = normalize(SKILL.read_text(encoding="utf-8")).lower()
    assert text.count(CLEAN) == 1


def test_step_5_counts_an_absent_field_as_empty_in_fast_mode():
    assert conditions_above_clean(
        r"\babsent field counts as empty\b", r"`fast` mode", r"`audit-sessions`"
    )


def test_step_5_still_offers_to_fix_critical_findings():
    assert conditions_above_clean(r"\bif critical findings exist\b", r"offer to fix")


def test_step_5_names_a_failed_audit_and_says_its_inputs_were_not_read():
    assert conditions_above_clean(
        r"\bfail\b",
        r"\b(which|name|names)\b[^.;]*\baudits?\b|\baudits?\b[^.;]*\bby name\b",
        r"\binputs\b",
        r"\bnot (been )?read\b|\bunread\b",
    )


def test_step_5_names_an_overfull_context():
    blocks = step_5_blocks()
    failed = conditions_above_clean(r"\bfail\b", r"\binputs\b")
    assert len(failed) == 1
    # Every block on this topic, so no second one can exempt the condition.
    overfull = [
        block
        for block in blocks
        if re.search(r"context overhead|over_budget|pct_of_window", block)
    ]
    assert len(overfull) == 1
    # The whole block, so no added text can cancel or reverse the message.
    assert re.fullmatch(
        r"- if `audit-context` `over_budget` is true"
        r" or its `pct_of_window` is above 30: "
        r"say that the context overhead is over its limit, "
        r"and give `totals\.loaded_overhead`, `budget` and `pct_of_window`\.",
        overfull[0],
    )
    assert blocks.index(overfull[0]) < blocks.index(failed[0]) < clean_index()
