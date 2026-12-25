---
prd: docs/dev/project-management/prds/wip/00019-fix-false-config-audit-signals-v1.md
review: 1
date: 2026-12-25
head_sha: 7fd4ff4bcc078e360453ececf8f86c06a8c80f74
codex_thread_id: 01a2aae5-ae3e-72c0-8733-2df439ea65a1
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: d893e5fd
  carl: df76ec1e
---

# Review: 00019-fix-false-config-audit-signals-v1

Diff range: `4ff31196d4a1c92dc5589b866a587172cb9c6fff..7fd4ff4bcc078e360453ececf8f86c06a8c80f74`

codex_rung_guard: not fired

## Review Summary

Reviewed: 2 completed tasks against PRD 00019. No critical and no high finding.

- Alice, Blake and Bob (codex, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- The first staging ran no tests, because `python3` is 3.15 without pytest. No reviewer was dispatched on it. The cycle was restaged with Python 3.14.
- **Consolidation was corrected model-side.** `consolidate_findings.py` left the paraphrases of R1 and R2 in separate rows and folded three Blake findings into one. The table below pairs R1 and R2 and lists the Blake findings separately.
- Fail-first replay: 56 touched cases ran, 48 failed against the base commit, 8 passed (R5).
- The per-task reviews failed in the build session, so this is the first code review of these commits.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟡 | The `RecursionError` skip in `_logged_commands` has no test, so removing it from the `except` would let one deeply nested log line crash the audit with the suite still green. Add a deeply nested JSON line (for example `b"[" * 100_000`) to the bad-line parametrize list of `test_unused_permissions_bad_log_line_does_not_hide_later_lines` and keep the existing expected findings. | skills/audit-config/scripts/test_checks.py:175 | 1 | ALICE, BOB |
| R2 | [2/3] | 🟡 | `_logged_commands` nests six blocks deep (for, try, with, for, if, if), above the 4-level limit. Move open and parse into a per-file generator of JSON objects, and use guard clauses for the allow rows. Keep the live-log and rotated-log OSError behavior unchanged. | skills/audit-config/scripts/checks_permissions.py:222 | 1 | ALICE, BOB |
| R3 | [1/3] | 🟡 | A Bash grant whose command word never leads a logged `cmd` is not reported "no usage" unless some row has `decision == "allow"`. An empty log, or one with only ask/deny or `cmd`-only rows, gives an INFO "records no allow decisions" instead. The PRD defines the verdict from `cmd` alone and says "a log without it keeps the finding"; it does not specify the extra gate. | skills/audit-config/scripts/checks_permissions.py:192 | 1 | BLAKE |
| R4 | [1/3] | 🟡 | A truthy malformed `deny` value, such as a string, suppresses the no-deny warning across all four settings files. Require a non-empty list of rule strings before counting it. | skills/audit-config/scripts/audit_config.py:54 | 2 | BOB |
| R5 | [1/3] | 🟡 | Eight touched test cases pass against the pre-change code (the no-deny, unparseable-file and same-file conflict tests, and two more), so they do not pin the new cross-level behavior. | skills/audit-config/scripts/test_audit_config.py:512 | 2 | BOB, mech-check |
| R6 | [1/3] | ⚪ | README does not say that unused-grant verdicts now need warden's audit log with `auditAllowDecisions: true`; warden is still described only as enabling `/warden:review-decisions`. | README.md:76 | 1 | ALICE |
| R7 | [1/3] | ⚪ | Unspecified source: the `.1` rotation is read along with the live log, and its rows can clear grants and satisfy the allow-row gate. | skills/audit-config/scripts/checks_permissions.py:222 | 1 | BLAKE |
| R8 | [1/3] | ⚪ | Unspecified output: the LOW title carries a date window built from the `ts` of allow rows, a field that the PRD never names. | skills/audit-config/scripts/checks_permissions.py:195 | 1 | BLAKE |
| R9 | [1/3] | ⚪ | An unreadable or partly read `.1` rotation is swallowed silently. Grants used only in that file can then be reported LOW "no usage" with no sign that data is missing. | skills/audit-config/scripts/checks_permissions.py:240 | 1 | BLAKE |
| R10 | [1/3] | ⚪ | A live log that exists but cannot be opened is reported as "usage telemetry absent", which hides the read error. | skills/audit-config/scripts/checks_permissions.py:241 | 1 | BLAKE |
| R11 | [1/3] | ⚪ | `{"permissions": null}` in a settings file crashes the audit: `check_permissions` calls `.get` on None, while the new union line in `run()` guards against it. Found by reading, not run. | skills/audit-config/scripts/checks_permissions.py:131 | 2 | BLAKE |

## Alice

Three findings: R1, R2 and R6.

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

## Blake

Six findings: R3 and R7 to R11.

B1: fail
B2: pass
B3: fail
B4: pass
B5: pass
B6: fail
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

FIX: R4, R5, R1 and R2, all medium.

VERIFY: none.

KNOWN: none.

R1: fail
R2: fail
R3: pass
R4: pass
R6: pass
R7: fail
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

Verdict: 11 findings
Tests: 1215 passed, 0 failed, 0 skipped (suite run this cycle)
