---
prd: docs/dev/project-management/prds/wip/00011-add-audit-spend-skill-v1.md
review: 1
date: 2026-12-25
head_sha: fd102bf83235baea32b71d2ff001c8bed841cae4
codex_thread_id: 01a2af18-5034-7fa2-bbbb-4cc10a2a4a92
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: aff9f8b5
  carl: f5c476c0
---

# Review: 00011-add-audit-spend-skill-v1

Diff range: `6ccffdd137f2e24b3dcc7b098797f6656479ee8e..fd102bf83235baea32b71d2ff001c8bed841cae4`

codex_rung_guard: not fired

## Review Summary

Full review of tasks 1 and 2. No critical finding. One high finding: an unreadable directory is dropped silently.

- Alice, Blake and Bob (codex, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **Consolidation was corrected model-side.** The script left two shared findings in separate rows (unreadable directory, untested orchestrator rule). They are merged below: 19 script rows became 17. The merged row keeps the higher severity.
- Alice and Blake each reproduced the unreadable-directory finding with a chmod 000 project.
- Bob's two VERIFY items were run in this cycle, so they were not queued:
  - `audit_spend.py --json-only` on the real config dir: exit 0 in 12.1 s, 4602 files, 95237 turns, nothing skipped.
  - `validate_skill.py skills/audit-spend`: the skill is valid.
- The fail-first replay was skipped by its runner (`No module named pytest` in the base worktree run). The script and its tests are new in this PRD.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/3] | 🟠 | An unreadable directory under `projects/` is dropped silently because `Path.glob` swallows the PermissionError. A probe with one readable and one chmod-000 project exited 0 with `projects: 1`, `unreadable_files: []` and no INFO finding, which breaks the skipped-input contract. Walk in a way that surfaces directory errors (for example `os.walk` with `onerror`), record them in `unreadable_files`, and add a test | skills/audit-spend/scripts/audit_spend.py:148 | 1 | ALICE, BLAKE, BOB |
| R2 | [2/3] | 🟡 | The `box` fixture is defined identically in both new test files. Define it once in the skill's `conftest.py` and remove both copies | skills/audit-spend/scripts/test_audit_spend_findings.py:28 | 1 | ALICE, BOB |
| R3 | [2/3] | 🟡 | `--budget-prefix` accepts 0 and negative values (`--days` is validated, this flag is not), which yields a meaningless MEDIUM finding | skills/audit-spend/scripts/audit_spend.py:373 | 1 | BLAKE, BOB |
| R4 | [2/3] | 🟡 | The new Step 5 rule that blocks "Setup is clean" on skipped audit-spend input has no test, so deleting it leaves the suite green. Add an `audit-spend` case (`unparseable_lines`, `invalid_usage_rows`, `unreadable_files`) to the parametrized Step 5 conditions in `lib/tests/test_skipped_input_contract.py`, which already pins the other audits' lines | skills/audit-claude-config/SKILL.md:93 | 2 | ALICE, BOB |
| R5 | [1/3] | 🟡 | The canary only proves that a file named for the running session exists: `session_ids` is filled before the file is parsed, so a running transcript with zero usable turns (unreadable, or schema drift such as a changed `type` value, which line 92 skips uncounted) still passes while older sessions supply the report | skills/audit-spend/scripts/audit_spend.py:160 | 1 | BLAKE |
| R6 | [1/3] | 🟡 | Flooring the median before comparison suppresses a genuine budget breach. Contexts of 50000 and 50001 have a median of 50000.5. Preserve the exact median for metrics and comparison, round only the title and add a boundary test. | skills/audit-spend/scripts/audit_spend.py:187 | 1 | BOB |
| R7 | [1/3] | 🟡 | An invalid first main turn disappears before boot detection. A pre-window turn with missing usage followed by a valid recent turn incorrectly contributes boot context. Track the first main turn independently of usage validity and test this sequence. | skills/audit-spend/scripts/audit_spend.py:100 | 1 | BOB |
| R8 | [1/3] | 🟡 | The single-session finding reports only a percentage and never identifies the largest session. Include its project and session in the fix text, preserving the required title, and assert both identifiers in the existing test. | skills/audit-spend/scripts/audit_spend.py:252 | 1 | BOB |
| R9 | [1/3] | 🟡 | Direct report writes can truncate the previous same-day report before a write failure. Write a temporary sibling, replace the target after success and test that a failed write preserves the previous report. | skills/audit-spend/scripts/audit_spend.py:388 | 1 | BOB |
| R10 | [1/3] | 🟡 | Raw model and path values containing pipes or newlines break Markdown tables. Escape cell delimiters and normalize line breaks during rendering. Add a fixture containing both characters. | skills/audit-spend/scripts/audit_spend.py:311 | 1 | BOB |
| R11 | [1/3] | ⚪ | No test renders the report with no first-turn context, so the `n/a` cells for median and p90 are never exercised | skills/audit-spend/scripts/audit_spend.py:334 | 1 | ALICE |
| R12 | [1/3] | ⚪ | The canary is skipped when `CLAUDE_CODE_SESSION_ID` is unset or empty, and nothing in `scanned` says it did not run | skills/audit-spend/scripts/audit_spend.py:172 | 1 | BLAKE |
| R13 | [1/3] | ⚪ | Error exits discard the fail-loud counters: if every row is invalid, stderr says only "no usable turn in the window" and gives no unparseable, invalid-usage or unreadable counts | skills/audit-spend/scripts/audit_spend.py:170 | 1 | BLAKE |
| R14 | [1/3] | ⚪ | The PRD structure says SKILL.md does "present + offer" in the audit-filesystem shape, but it has no offer step (the PRD also says there is no consent path, so the intent is ambiguous) | skills/audit-spend/SKILL.md:37 | 2 | BLAKE |
| R15 | [1/3] | ⚪ | The report labels every share as Opus-weighted, although model mix and sidechain turn share use turn counts. Distinguish weighted spend shares from turn shares in the explanatory sentence. | skills/audit-spend/scripts/audit_spend.py:353 | 1 | BOB |
| R16 | [1/3] | ⚪ | The 100000-turn fixture does not establish performance over the approximately 5 GB real window. Run `time python3 skills/audit-spend/scripts/audit_spend.py --json-only` against the real configuration and confirm exit 0 within 60 seconds. | skills/audit-spend/scripts/test_audit_spend.py:269 | 1 | BOB |
| R17 | [1/3] | ⚪ | Confirm the authoring acceptance gate by running `python3 skills/audit-authoring/scripts/validate_skill.py skills/audit-spend` and checking for success. | skills/audit-spend/SKILL.md:1 | 2 | BOB |

## Alice

[ALICE] 🟡 An unreadable directory under `projects/` is dropped silently because `Path.glob` swallows the PermissionError. A probe with one readable and one chmod-000 project exited 0 with `projects: 1`, `unreadable_files: []` and no INFO finding, which breaks the skipped-input contract. Walk in a way that surfaces directory errors (for example `os.walk` with `onerror`), record them in `unreadable_files`, and add a test | File: skills/audit-spend/scripts/audit_spend.py:148 | Task: 1
[ALICE] 🟡 The new Step 5 rule that blocks "Setup is clean" on skipped audit-spend input has no test, so deleting it leaves the suite green. Add an `audit-spend` case (`unparseable_lines`, `invalid_usage_rows`, `unreadable_files`) to the parametrized Step 5 conditions in `lib/tests/test_skipped_input_contract.py`, which already pins the other audits' lines | File: skills/audit-claude-config/SKILL.md:93 | Task: 2
[ALICE] 🟡 The `box` fixture is defined identically in both new test files. Define it once in the skill's `conftest.py` and remove both copies | File: skills/audit-spend/scripts/test_audit_spend_findings.py:28 | Task: 1
[ALICE] ⚪ No test renders the report with no first-turn context, so the `n/a` cells for median and p90 are never exercised | File: skills/audit-spend/scripts/audit_spend.py:334 | Task: 1

R1: fail
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
R10: fail
R11: pass
R12: pass
R13: pass

## Blake

[BLAKE] 🟡 An unreadable project or subagent directory is dropped without a trace because `Path.glob` swallows PermissionError: with a chmod 000 project dir in a temp fixture the run exits 0, `unreadable_files` is empty and no INFO finding appears, so totals shrink silently (breaks the skipped-input contract) | File: skills/audit-spend/scripts/audit_spend.py:148 | Task: 1
[BLAKE] 🟡 The canary only proves that a file named for the running session exists: `session_ids` is filled before the file is parsed, so a running transcript with zero usable turns (unreadable, or schema drift such as a changed `type` value, which line 92 skips uncounted) still passes while older sessions supply the report | File: skills/audit-spend/scripts/audit_spend.py:160 | Task: 1
[BLAKE] ⚪ The canary is skipped when `CLAUDE_CODE_SESSION_ID` is unset or empty, and nothing in `scanned` says it did not run | File: skills/audit-spend/scripts/audit_spend.py:172 | Task: 1
[BLAKE] ⚪ Error exits discard the fail-loud counters: if every row is invalid, stderr says only "no usable turn in the window" and gives no unparseable, invalid-usage or unreadable counts | File: skills/audit-spend/scripts/audit_spend.py:170 | Task: 1
[BLAKE] ⚪ `--budget-prefix` accepts 0 and negative values (`--days` is validated, this flag is not), which yields a meaningless MEDIUM finding | File: skills/audit-spend/scripts/audit_spend.py:373 | Task: 1
[BLAKE] ⚪ The PRD structure says SKILL.md does "present + offer" in the audit-filesystem shape, but it has no offer step (the PRD also says there is no consent path, so the intent is ambiguous) | File: skills/audit-spend/SKILL.md:37 | Task: 2

B1: pass
B2: pass
B3: pass
B4: pass
B5: pass
B6: pass
B7: pass
B8: pass
B9: pass
B10: pass
B11: pass
B12: pass
B13: pass
B14: pass
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

FIX:
[BOB] 🟠 Recursive `Path.glob()` can silently skip unreadable directories, allowing incomplete totals and a clean verdict. Collect traversal errors through `os.walk(onerror=...)`, preserve sorted file order and test an unreadable subtree alongside a readable project. | File: skills/audit-spend/scripts/audit_spend.py:148 | Task: 1
[BOB] 🟡 Flooring the median before comparison suppresses a genuine budget breach. Contexts of 50000 and 50001 have a median of 50000.5. Preserve the exact median for metrics and comparison, round only the title and add a boundary test. | File: skills/audit-spend/scripts/audit_spend.py:187 | Task: 1
[BOB] 🟡 An invalid first main turn disappears before boot detection. A pre-window turn with missing usage followed by a valid recent turn incorrectly contributes boot context. Track the first main turn independently of usage validity and test this sequence. | File: skills/audit-spend/scripts/audit_spend.py:100 | Task: 1
[BOB] 🟡 The single-session finding reports only a percentage and never identifies the largest session. Include its project and session in the fix text, preserving the required title, and assert both identifiers in the existing test. | File: skills/audit-spend/scripts/audit_spend.py:252 | Task: 1
[BOB] 🟡 Direct report writes can truncate the previous same-day report before a write failure. Write a temporary sibling, replace the target after success and test that a failed write preserves the previous report. | File: skills/audit-spend/scripts/audit_spend.py:388 | Task: 1
[BOB] 🟡 Raw model and path values containing pipes or newlines break Markdown tables. Escape cell delimiters and normalize line breaks during rendering. Add a fixture containing both characters. | File: skills/audit-spend/scripts/audit_spend.py:311 | Task: 1
[BOB] 🟡 `--budget-prefix` accepts negative values and produces meaningless budget findings. Reject negative budgets through argparse and test the boundary. | File: skills/audit-spend/scripts/audit_spend.py:373 | Task: 1
[BOB] 🟡 Both test modules duplicate the `box` fixture solely to call `make_sandbox`. Define the fixture once in the shared conftest and remove both wrappers. | File: skills/audit-spend/scripts/test_audit_spend_findings.py:28 | Task: 1
[BOB] 🟡 The new orchestrator rule has no regression test covering its three skipped-input fields. Extend the existing skipped-input contract tests to pin each field and the incomplete-totals warning. | File: skills/audit-claude-config/SKILL.md:93 | Task: 2
[BOB] ⚪ The report labels every share as Opus-weighted, although model mix and sidechain turn share use turn counts. Distinguish weighted spend shares from turn shares in the explanatory sentence. | File: skills/audit-spend/scripts/audit_spend.py:353 | Task: 1

VERIFY:
[BOB] ⚪ The 100000-turn fixture does not establish performance over the approximately 5 GB real window. Run `time python3 skills/audit-spend/scripts/audit_spend.py --json-only` against the real configuration and confirm exit 0 within 60 seconds. | File: skills/audit-spend/scripts/test_audit_spend.py:269 | Task: 1
[BOB] ⚪ Confirm the authoring acceptance gate by running `python3 skills/audit-authoring/scripts/validate_skill.py skills/audit-spend` and checking for success. | File: skills/audit-spend/SKILL.md:1 | Task: 2

KNOWN:
- (none)

R1: fail
R2: fail
R3: pass
R4: pass
R6: pass
R7: fail
R8: pass
R9: fail
R10: fail
R11: pass
R12: pass
R13: pass
D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Verification-check queue

No queue file. Both VERIFY items were run in this cycle.

Verdict: 17 findings
Tests: 1701 passed, 0 failed, 0 skipped (reused from last-verification.json at fcd1f83)
