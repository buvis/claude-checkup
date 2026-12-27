---
prd: docs/dev/project-management/prds/wip/00020-fix-false-sessions-context-authoring-signals-v1.md
review: 1
date: 2026-12-27
head_sha: b20d8f09958e7e54217e8f803f1839a5518ef459
codex_thread_id: 01a2b8ea-e1e4-7a72-88d4-a550b5ea0e09
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 0b068131
  carl: 3452d071
---

# Review: 00020-fix-false-sessions-context-authoring-signals-v1

Diff range: `65968d1903a693b55b46ece7dfee20f5bece64d8..b20d8f09958e7e54217e8f803f1839a5518ef459`

codex_rung_guard: not fired

## Review Summary

Reviewed: 5 completed tasks
PRDs checked: 00020-fix-false-sessions-context-authoring-signals-v1

### Agent Status

- Alice: available
- Blake: available
- Bob: available (codex, inlined prompt)
- Carl: unavailable. The copilot backend exited 1 twice (first run and the one retry): `Model "gemini-3.8-flash" is not available.` The diff holds no UI code.

Context pack: ok.

Consolidation: script, then five model-side merges. The script gave 23 rows, all from one reviewer each, because it did not match paraphrases of the same defect. Merged by hand:

- R1: Blake's nested-fence row, Bob's nested-fence row and Blake's swallowed-TODO row. One cause: the fence patterns in `_strip_code` ignore line starts and fence length. The swallowed-TODO half was raised by Blake only (and by the task reviewer in the build phase). Both halves were reproduced in this session with a probe script.
- R2: Alice and Bob on the double project-memory listing.
- R3: Alice (low) and Bob (medium) on the unguarded permission tests.
- R4: Alice and Bob on the length of `test_analyze.py`.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟡 | `_strip_code` mis-pairs fences: the patterns match a fence marker anywhere in a line and ignore the fence length. A TODO in a three-backtick block inside a four-backtick fence still warns, and a bare TODO line between two inline mentions of a fence marker (for example `~~~` in backticks) is silently swallowed. Track the opening fence character and length at line starts. Add a regression test for each case. | skills/audit-authoring/scripts/validate_skill.py:211 | 5 | BLAKE, BOB |
| R2 | [2/3] | 🟡 | `_project_memory` runs twice in every `run` (at line 359 and at line 270 inside `_memory_extras`), so each project and memory directory is listed again and the two snapshots can differ. Call it once in `run`, then pass the list to both the `_prose` loop and `_memory_extras`. | skills/audit-context/scripts/audit_context.py:359 | 3 | ALICE, BOB |
| R3 | [2/3] | 🟡 | The new chmod-0 tests have no root or `geteuid` skip, unlike skills/audit-context/scripts/test_audit_context.py:498, so they fail when run as root. The unguarded `os.mkfifo` in a parametrize list at line 283 also breaks collection where `mkfifo` is absent. | skills/audit-context/scripts/test_audit_context_components.py:40 | 3 | ALICE, BOB |
| R4 | [2/3] | ⚪ | `test_analyze.py` is 833 lines, over the 800-line limit. It was already over (826) and this diff added 7. | skills/audit-sessions/scripts/test_analyze.py:723 | 1 | ALICE, BOB |
| R5 | [1/3] | 🟡 | `_open_regular` uses `os.O_NONBLOCK`, which does not exist on Windows. The `AttributeError` is not caught, so every audit-context run there ends in a traceback, where the old code ran. | skills/audit-context/scripts/audit_context.py:91 | 2 | ALICE |
| R6 | [1/3] | 🟡 | Duplicate imports consume the cumulative byte budget before deduplication. Repeated `@CLAUDE.md` also violates the single-read requirement. | skills/audit-context/scripts/audit_context.py:283 | 3 | BOB |
| R7 | [1/3] | 🟡 | Truncating the project memory directory can drop `MEMORY.md` and lose its required always-loaded component. | skills/audit-context/scripts/audit_context.py:244 | 3 | BOB |
| R8 | [1/3] | 🟡 | A file that grows beyond the read limit consumes bytes without debiting `_input_bytes`. | skills/audit-context/scripts/audit_context.py:117 | 3 | BOB |
| R9 | [1/3] | 🟡 | `json.loads` accepts `NaN` and `Infinity`. Invalid settings containing either value alongside a `[1m]` model select 1M without reporting a skip. | skills/audit-context/scripts/audit_context.py:134 | 2 | BOB |
| R10 | [1/3] | 🟡 | The descriptor cleanup call sits outside the exception handler. An `os.close` failure terminates the audit before recording the skipped input. | skills/audit-context/scripts/audit_context.py:103 | 2 | BOB |
| R11 | [1/3] | 🟡 | An unexpandable import such as `~nosuchuser/x.md` is reported with the config directory prepended. | skills/audit-context/scripts/audit_context.py:59 | 3 | BOB |
| R12 | [1/3] | 🟡 | `_newest_transcript` retains every candidate tuple to select one maximum. | skills/audit-context/scripts/audit_context.py:292 | 3 | BOB |
| R13 | [1/3] | 🟡 | The size-limit tests exercise rejection by `fstat` but omit the specified growth case. | skills/audit-context/scripts/test_audit_context_components.py:285 | 3 | BOB |
| R14 | [1/3] | 🟡 | `test_no_sessions_yield_no_rule_findings` passes against the old implementation and cannot detect either title regression. | skills/audit-sessions/scripts/test_analyze_rule_titles.py:48 | 1 | BOB, mech-check |
| R15 | [1/3] | 🟡 | The replay reports 30 context tests passing against the old implementation. Confirm each changed behavior has a failing baseline case. | skills/audit-context/scripts/test_audit_context.py:358 | 2 | BOB, mech-check |
| R16 | [1/3] | ⚪ | Limits the PRD does not ask for (20 MB cumulative read budget, 10000-entry directory cap) can drop readable files from the totals. The cap also keeps an arbitrary scandir-order subset, so the newest transcript can be missed in a very large project directory (the path is listed in skipped). | skills/audit-context/scripts/audit_context.py:76 | general | BLAKE |
| R17 | [1/3] | ⚪ | All nine trigger-split tests pass against the baseline. The PRD explicitly requires locking previously shipped descriptions without changing them. | skills/audit-authoring/scripts/test_trigger_split.py:51 | 4 | BOB, mech-check |
| R18 | [1/3] | ⚪ | Path-scoped rules contribute to always-loaded totals even when loaded on demand. The approved design explicitly requires every matching rules file to count as always loaded. | skills/audit-context/scripts/audit_context.py:273 | 3 | BOB |

## Alice

- Medium: `os.O_NONBLOCK` is absent on Windows. (R5)
- Medium: `_project_memory` runs twice per run. (R2)
- Low: chmod-0 tests have no root guard, and `os.mkfifo` is unguarded. (R3)
- Low: `test_analyze.py` is 833 lines. (R4)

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
R13: fail

## Blake

- Medium: a TODO in a nested fence still warns. (R1)
- Medium: a bare TODO between two inline fence mentions is swallowed. (R1)
- Low: read budget and directory cap are not in the PRD. (R16)

B1: fail
B6: fail
B2 to B5 and B7 to B19: pass

## Bob

- FIX: R1, R2, R3, R6 to R14
- VERIFY: R15. Not queued: the text names no exact command, and Bob's persona defines no queue source.
- KNOWN: R4, R17, R18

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
R13: fail

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Mechanical checks

- Tautological shapes: none in 128 test functions.
- Fail-first replay: 137 touched tests ran against the base, 97 failed, 40 passed (absorbed into R14, R15 and R17).

The gate command prints no `PASS/FAIL/SKIP/EXIT` line, so `review-stage` and `autopilot verify` recorded no counts. The count below comes from the pytest summary in the gate log (`dev/bin/release-checks`, exit 0).

Verdict: 18 findings
Tests: 3136 passed (suite run this cycle)
