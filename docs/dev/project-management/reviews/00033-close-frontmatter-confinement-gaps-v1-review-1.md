---
prd: docs/dev/project-management/prds/wip/00033-close-frontmatter-confinement-gaps-v1.md
review: 1
date: 2026-12-27
head_sha: 94098aa3609e62aefe30829270ac75bed8506395
codex_thread_id: 01a2b8bf-0ab6-7530-b144-e8c809b60c22
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 350eaa1b
  carl: 954bb1a4
---

# Review: 00033-close-frontmatter-confinement-gaps-v1

Diff range: `2cec49af1402710bdfb886e4fb768378b5b565c2..94098aa3609e62aefe30829270ac75bed8506395`

codex_rung_guard: not fired

## Review Summary

Reviewed: 2 completed tasks
PRDs checked: 00033-close-frontmatter-confinement-gaps-v1

### Agent Status

- Alice: available
- Blake: available
- Bob: available (codex, inlined prompt)
- Carl: unavailable. The copilot backend exited 1 twice (first run and the one retry): `Model "gemini-3.8-flash" is not available.` The diff holds no UI code.

Context pack: ok. Consolidation: script.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [1/3] | 🟡 | F1 The unchecked-link tests assert the Python return value but leave the required CLI warning summary and exit code untested. | skills/audit-authoring/scripts/test_validate_skill.py:453 | 2 | BOB |
| R2 | [1/3] | 🟡 | F2 The mixed-link test duplicates permission setup and skips on privileged hosts. The existing fail_stat helper can simulate both denied targets deterministically. | skills/audit-authoring/scripts/test_validate_skill_unchecked_links.py:49 | 2 | BOB |
| R3 | [1/3] | 🟡 | 176 touched test(s) pass against the pre-change code: test_typed_returns_none_for_a_stray_line_after_a_closed_value +170 more | lib/tests/test_frontmatter.py | general | mech-check |
| R4 | [1/3] | 🟡 | 54 touched test(s) pass against the pre-change code: test_typed_lists_the_key_closed_at_column_zero_and_reads_on +48 more | lib/tests/test_frontmatter_confinement.py | general | mech-check |
| R5 | [1/3] | ⚪ | Tests go beyond the spec, which allows one new validator test and no new parser test function: a new test file with two test functions, extra parser cases, and an extra STRAY_LINES row after the one that was to be last. No production behaviour is affected. | skills/audit-authoring/scripts/test_validate_skill_unchecked_links.py:35 | general | BLAKE |

## Alice

No issues found.

R1: pass
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: pass
R13: pass

## Blake

- Low: tests go beyond the spec: a new test file with two test functions, extra parser cases, and an extra STRAY_LINES row. No production behaviour is affected. (R5)

B1 to B19: pass

## Bob

- Medium: F1 The CLI warning summary and exit code are not asserted for an unchecked link. (R1)
- Medium: F2 The mixed-link test duplicates permission setup and skips on privileged hosts. (R2)

R1: fail
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: pass
R13: pass

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

VERIFY bucket: none, so no check is queued.

## Mechanical checks

- Tautological shapes: none in 89 test functions.
- Fail-first replay: 354 touched tests ran against the base, 124 failed, 230 passed. The replay works per test function, so it counts the existing parameter cases of each touched function (R3, R4).

The gate command prints no `PASS/FAIL/SKIP/EXIT` line, so `review-stage` recorded no counts. The counts below come from the pytest summary in this cycle's gate log (`dev/bin/release-checks`, exit 0).

Verdict: 5 findings
Tests: 2994 passed (suite run this cycle)
