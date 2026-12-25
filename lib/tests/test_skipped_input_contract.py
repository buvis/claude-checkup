"""Tests for the skipped-input rule and the full-audit Step 5 verdict."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CONVENTIONS = ROOT / "reference" / "conventions.md"
SKILL = ROOT / "skills" / "audit-claude-config" / "SKILL.md"
CLEAN = "setup is clean"


def normalize(text):
    return re.sub(r"\s+", " ", text)


def heading_lines(path, prefix):
    """Body of the one `## ` section whose heading starts with prefix."""
    lines = path.read_text(encoding="utf-8").splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith(prefix)]
    assert len(starts) == 1
    body = lines[starts[0] + 1 :]
    end = next((i for i, line in enumerate(body) if line.startswith("## ")), len(body))
    return body[:end]


def split_blocks(lines):
    """Each list item or paragraph, lowercased."""
    blocks = [[]]
    for line in lines:
        text = line.strip()
        if re.match(r"([-*]|\d+\.) ", text):
            blocks.append([text])
        elif not text:
            blocks.append([])
        else:
            blocks[-1].append(text)
    return [normalize(" ".join(block)).lower() for block in blocks if block]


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
    ],
    ids=["high_finding", "config_skipped", "context_skipped", "sessions_unparseable"],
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
