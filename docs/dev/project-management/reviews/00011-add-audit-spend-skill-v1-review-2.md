---
prd: docs/dev/project-management/prds/wip/00011-add-audit-spend-skill-v1.md
review: 2
date: 2026-12-25
head_sha: d9c9340fea0d16dab566b68c88f537271848fdee
codex_thread_id: 01a2af18-5034-7fa2-bbbb-4cc10a2a4a92
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 434d5908
  carl: ddf2efe2
---

# Review: 00011-add-audit-spend-skill-v1

Diff range: `fd102bf83235baea32b71d2ff001c8bed841cae4..d9c9340fea0d16dab566b68c88f537271848fdee`

codex_rung_guard: not fired

## Review Summary

Incremental review of the cycle 1 rework (tasks 3, 4 and 5). No critical or high finding.

- Alice, Blake and Bob (codex, inlined prompt, resumed thread) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **Consolidation was corrected model-side.** The script folded three different defects in `audit_spend.py` into one row with three finders. They are split below (inaccessible project link, invalid UTF-8 byte, missing symlink test): 8 script rows became 10. R1 keeps Bob's higher severity.
- The fail-first replay was skipped by its runner (`No module named pytest` in the base worktree run).

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟡 | The unreadable-directory fix misses a symlinked project whose target cannot be stat'ed: `project.is_dir()` returns False on Python 3.14 (in the CI matrix), so the project is dropped silently (probe: exit 0, `projects: 1`, `unreadable_files: []`), and on 3.9 the same input aborts the whole audit with exit 1; drop the `is_dir()` filter, walk every `root.glob("*")` entry, have `record` ignore only `NotADirectoryError` and `FileNotFoundError`, and add a test | skills/audit-spend/scripts/audit_spend.py:153 | 3 | ALICE, BOB |
| R2 | [1/3] | 🟡 | One invalid UTF-8 byte is not skipped as one bad line. The decode error aborts the file read and drops the valid lines around it. Probe: one bad byte on line 3 of a 203-line transcript lost all 202 good turns and the run exited 1 with "no usable turn". The spec says to skip unparseable lines and count them. | skills/audit-spend/scripts/audit_spend.py:117 | general | BLAKE |
| R3 | [1/3] | 🟡 | The canary passes on the running session's file name alone, because the id is recorded before the file is read. Probes: an unreadable current transcript, one with drifted usage fields, and one with a renamed row type all exited 0 when an older session still parsed. The renamed-type case raised no counter or finding at all. The spec expects schema drift to fail loud. | skills/audit-spend/scripts/audit_spend.py:172 | general | BLAKE |
| R4 | [1/3] | 🟡 | Directory errors accumulate in filesystem traversal order before transcript paths are sorted. Multiple unreadable directories can produce different JSON and Markdown ordering for identical inputs. Sort `unreadable_files` by path before reporting and test reversed traversal order. | skills/audit-spend/scripts/audit_spend.py:149 | 3 | BOB |
| R5 | [1/3] | 🟡 | The Step 5 test still passes if both `or` operators become `and`, allowing incomplete scans to receive a clean verdict. Pin both disjunctions in the spend condition patterns. | lib/tests/test_skipped_input_contract.py:80 | 4 | BOB |
| R6 | [1/3] | ⚪ | No test pins that symlinked project directories are still scanned, although the new walk depends on it (comment at line 151); replacing the per-project walk with `os.walk(root)` would silently drop them, so add a test that symlinks a project directory into `projects/` and asserts its turns are counted | skills/audit-spend/scripts/audit_spend.py:151 | 3 | ALICE |
| R7 | [1/3] | ⚪ | A token count too large for a float passes row validation and then crashes the whole audit ("int too large to convert to float", exit 1). It is not counted as one invalid usage row. | skills/audit-spend/scripts/audit_spend.py:73 | general | BLAKE |
| R8 | [1/3] | ⚪ | A message id copied into a second transcript is credited to whichever path sorts first, not to the original session. With random session ids, top-session and single-session shares can name the copy instead of the source. | skills/audit-spend/scripts/audit_spend.py:128 | general | BLAKE |
| R9 | [1/3] | ⚪ | The unreadable-directory test depends on `chmod(0)`, which does not prevent privileged runners from reading the directory. Mock `os.scandir` to raise `PermissionError` for the selected directory while preserving real traversal elsewhere. | skills/audit-spend/scripts/test_audit_spend_findings.py:173 | 3 | BOB |
| R10 | [1/3] | ⚪ | Dispatch IDs `aff9f8b5` and `f5c476c0` each have two completion records with conflicting durations in both metrics files. The Autopilot metrics writer is outside this PRD's scope. | docs/dev/project-management/autopilot/dispatch-metrics.jsonl:654 | general | BOB |

### Auto-dismissed (ledger)

- [BLAKE] ⚪ The canary is skipped without any notice when CLAUDE_CODE_SESSION_ID is unset. File: skills/audit-spend/scripts/audit_spend.py:184. Reason: single-voice; the plan decision says that the canary applies only when the variable is set

## Alice

[ALICE] ⚪ The unreadable-directory fix misses a symlinked project whose target cannot be stat'ed: `project.is_dir()` returns False on Python 3.14 (in the CI matrix), so the project is dropped silently (probe: exit 0, `projects: 1`, `unreadable_files: []`), and on 3.9 the same input aborts the whole audit with exit 1; drop the `is_dir()` filter, walk every `root.glob("*")` entry, have `record` ignore only `NotADirectoryError` and `FileNotFoundError`, and add a test | File: skills/audit-spend/scripts/audit_spend.py:153 | Task: 3
[ALICE] ⚪ No test pins that symlinked project directories are still scanned, although the new walk depends on it (comment at line 151); replacing the per-project walk with `os.walk(root)` would silently drop them, so add a test that symlinks a project directory into `projects/` and asserts its turns are counted | File: skills/audit-spend/scripts/audit_spend.py:151 | Task: 3

R1: pass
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

[BLAKE] 🟡 One invalid UTF-8 byte is not skipped as one bad line. The decode error aborts the file read and drops the valid lines around it. Probe: one bad byte on line 3 of a 203-line transcript lost all 202 good turns and the run exited 1 with "no usable turn". The spec says to skip unparseable lines and count them. | File: skills/audit-spend/scripts/audit_spend.py:117 | Task: general
[BLAKE] 🟡 The canary passes on the running session's file name alone, because the id is recorded before the file is read. Probes: an unreadable current transcript, one with drifted usage fields, and one with a renamed row type all exited 0 when an older session still parsed. The renamed-type case raised no counter or finding at all. The spec expects schema drift to fail loud. | File: skills/audit-spend/scripts/audit_spend.py:172 | Task: general
[BLAKE] ⚪ The canary is skipped without any notice when CLAUDE_CODE_SESSION_ID is unset. The run then only requires at least one project and one usable turn, and the output does not say the check did not run. | File: skills/audit-spend/scripts/audit_spend.py:184 | Task: general
[BLAKE] ⚪ A token count too large for a float passes row validation and then crashes the whole audit ("int too large to convert to float", exit 1). It is not counted as one invalid usage row. | File: skills/audit-spend/scripts/audit_spend.py:73 | Task: general
[BLAKE] ⚪ A message id copied into a second transcript is credited to whichever path sorts first, not to the original session. With random session ids, top-session and single-session shares can name the copy instead of the source. | File: skills/audit-spend/scripts/audit_spend.py:128 | Task: general

B1: fail
B2: pass
B3: pass
B4: pass
B5: fail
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
[BOB] 🟡 `project.is_dir()` runs before the traversal error handler. An inaccessible symlink target can therefore disappear silently on Python 3.14 or abort the scan on older versions. Use `project.stat()` with explicit `OSError` handling, retain the directory filter and test an inaccessible project link. | File: skills/audit-spend/scripts/audit_spend.py:153 | Task: 3
[BOB] 🟡 Directory errors accumulate in filesystem traversal order before transcript paths are sorted. Multiple unreadable directories can produce different JSON and Markdown ordering for identical inputs. Sort `unreadable_files` by path before reporting and test reversed traversal order. | File: skills/audit-spend/scripts/audit_spend.py:149 | Task: 3
[BOB] 🟡 The Step 5 test still passes if both `or` operators become `and`, allowing incomplete scans to receive a clean verdict. Pin both disjunctions in the spend condition patterns. | File: lib/tests/test_skipped_input_contract.py:80 | Task: 4
[BOB] ⚪ The unreadable-directory test depends on `chmod(0)`, which does not prevent privileged runners from reading the directory. Mock `os.scandir` to raise `PermissionError` for the selected directory while preserving real traversal elsewhere. | File: skills/audit-spend/scripts/test_audit_spend_findings.py:173 | Task: 3

VERIFY:
- (none)

KNOWN:
[BOB] ⚪ Dispatch IDs `aff9f8b5` and `f5c476c0` each have two completion records with conflicting durations in both metrics files. The Autopilot metrics writer is outside this PRD's scope. | File: docs/dev/project-management/autopilot/dispatch-metrics.jsonl:654 | Task: general

R1: fail
R2: fail
R3: pass
R4: pass
R6: pass
R7: pass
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

No queue file. No lens named a runnable check.

Verdict: 10 findings
Tests: 1706 passed, 0 failed, 0 skipped (reused from last-verification.json at 2feb808)
