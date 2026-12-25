---
prd: docs/dev/project-management/prds/wip/00013-add-audit-prefix-skill-v1.md
review: 2
date: 2026-12-25
head_sha: 059a2aca9026191cbe21d9a7c20946a73d9b5882
codex_thread_id: 01a2aa8e-bb12-7743-8483-b634d8592aac
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: f185b892
  carl: bbe5c9fc
  carl_retry: d7e14907
---

# Review: 00013-add-audit-prefix-skill-v1

Diff range: `87b7fd9e9c762a809085ee9c3763cc019a8b3469..059a2aca9026191cbe21d9a7c20946a73d9b5882`

codex_rung_guard: not fired

## Review Summary

Incremental review of rework tasks 4 and 5 against PRD 00013. No critical and no high finding.

- Alice, Blake and Bob (codex, resumed thread, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- No reviewer raised a cycle 1 rework item (R1 to R3, R5 to R12) again as unresolved. Bob raised narrower leftovers in the same code (R3 to R6).
- R2 repeats the settled deferral of cycle 1 (its R4).
- The mechanical fail-first replay line (15 touched tests pass against the pre-change code) is absorbed into R7.
- No reviewer ran a live `claude` probe. The PRD leaves that run to the user.
- Verification queue: none written. No lens raised a VERIFY item.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟡 | The new run_probe tests sit in the main() test file, not in the run_probe test file. They need an import-time `real_run_probe` capture (line 15) to get round the autouse stub, and they add `_fail_subprocess`, which duplicates `_fake_claude` at skills/audit-prefix/scripts/test_probe.py:41. Move the tail and stdin tests to test_probe.py, use `_fake_claude(monkeypatch, error=subprocess.CalledProcessError(1, argv, stdout, stderr))`, and delete the capture and `_fail_subprocess`. | skills/audit-prefix/scripts/test_audit_prefix.py:484 | 4 | ALICE, BOB |
| R2 | [1/3] | 🟡 | Probe transcript selection is racy: any `.jsonl` that appears in the project dir during the probe window is a candidate and the newest mtime wins. A session started meanwhile in the same project (likely for the default `~/.claude`) that is still writing can beat the probe's own file, so its tokens are reported and appended to history as the probe result. Nothing checks that the chosen transcript is the "reply ok" session | skills/audit-prefix/scripts/audit_prefix.py:56 | 1 | BLAKE |
| R3 | [1/3] | 🟡 | `_previous_row` accepts negative token counts from earlier versions. A previous value of -5 produces a false LOW finding with a negative growth percentage. Reject negative counts, preserve the existing zero-count behavior and add a regression case. | skills/audit-prefix/scripts/audit_prefix.py:167 | 4 | BOB |
| R4 | [1/3] | 🟡 | Any string qualifies as a history timestamp, including an empty string or invalid date. Validate timestamps with the shared ISO parser and test fallback to the newest valid row. | skills/audit-prefix/scripts/audit_prefix.py:168 | 4 | BOB |
| R5 | [1/3] | 🟡 | Deeply nested settings JSON raises an uncaught RecursionError after the paid probe. Catch it alongside ValueError, following lib/plugins.py:43, and test that the warning and history append survive. | skills/audit-prefix/scripts/audit_prefix.py:115 | 4 | BOB |
| R6 | [1/3] | 🟡 | Text-mode buffering can decode invalid UTF-8 beyond the first valid assistant record and reject an otherwise usable measurement. Iterate over binary lines and decode each required line separately. Add a valid first record followed by an invalid UTF-8 byte. | skills/audit-prefix/scripts/audit_prefix.py:75 | 4 | BOB |
| R7 | [1/3] | 🟡 | Fail-first replay found 15 of 49 touched cases passing against the previous revision. The trailing-garbage test also passes with the old whole-file reader. Retain compatibility cases and add a guarded iterator that fails on any read after the first assistant record. | skills/audit-prefix/scripts/test_audit_prefix.py:677 | general | BOB, mech-check |
| R8 | [1/3] | 🟡 | Both symlink regression tests exercise only skip-probe mode and omit the resolved history key. Add a mocked live-probe case and assert that real and symlink paths share one history baseline. | skills/audit-prefix/scripts/test_audit_prefix.py:618 | 4 | BOB |
| R9 | [1/3] | 🟡 | Dispatch IDs 8f72130f and 7a54779d each have two completion records with conflicting elapsed times in both metrics files. Correcting duplicate completion recording belongs to the Autopilot metrics writer outside this PRD. | docs/dev/project-management/autopilot/dispatch-metrics.jsonl:267 | general | BOB |
| R10 | [1/3] | ⚪ | `memory_bytes` looks for MEMORY.md under the encoded project path itself. Claude Code keys auto memory by git repository root, so for a `--project` that is a repo subdirectory or worktree the column silently reads 0 | skills/audit-prefix/scripts/audit_prefix.py:126 | 0 | BLAKE |

### Auto-dismissed (ledger)

- [BLAKE] 🟡 The PRD says the run compares against a "stored budget", but no budget is ever read back: it comes only from `--budget` or the 50000 default, and the `budget` written to history is never used. A deliberately raised budget therefore reverts on the next run and MEDIUM fires again. The fix text says "raise the limit with --budget" with no history note and does not say the raise lasts one run only | File: skills/audit-prefix/scripts/audit_prefix.py:149 — single-voice
- [BLAKE] ⚪ SKILL.md gives no tool timeout above 120s for the run command. The Bash tool's default is also 120s, so on a hung probe the tool can kill the script before its own timeout prints the required stderr message and exit 1 | File: skills/audit-prefix/SKILL.md:18 — single-voice
- [BLAKE] ⚪ "Previous" ignores `mode`, so an uncontrolled `--skip-probe` row becomes the creep baseline for the next probe run (and the reverse). This can raise false creep or hide real creep, and the finding does not say the two values were measured differently | File: skills/audit-prefix/scripts/audit_prefix.py:166 — single-voice

## Alice

[ALICE] 🟡 The new run_probe tests sit in the main() test file, not in the run_probe test file. They need an import-time `real_run_probe` capture (line 15) to get round the autouse stub, and they add `_fail_subprocess`, which duplicates `_fake_claude` at skills/audit-prefix/scripts/test_probe.py:41. Move the tail and stdin tests to test_probe.py, use `_fake_claude(monkeypatch, error=subprocess.CalledProcessError(1, argv, stdout, stderr))`, and delete the capture and `_fail_subprocess`. | File: skills/audit-prefix/scripts/test_audit_prefix.py:484 | Task: 4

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

[BLAKE] 🟡 The PRD says the run compares against a "stored budget", but no budget is ever read back: it comes only from `--budget` or the 50000 default, and the `budget` written to history is never used. A deliberately raised budget therefore reverts on the next run and MEDIUM fires again. The fix text says "raise the limit with --budget" with no history note and does not say the raise lasts one run only | File: skills/audit-prefix/scripts/audit_prefix.py:149 | Task: general
[BLAKE] 🟡 Probe transcript selection is racy: any `.jsonl` that appears in the project dir during the probe window is a candidate and the newest mtime wins. A session started meanwhile in the same project (likely for the default `~/.claude`) that is still writing can beat the probe's own file, so its tokens are reported and appended to history as the probe result. Nothing checks that the chosen transcript is the "reply ok" session | File: skills/audit-prefix/scripts/audit_prefix.py:56 | Task: 1
[BLAKE] ⚪ SKILL.md gives no tool timeout above 120s for the run command. The Bash tool's default is also 120s, so on a hung probe the tool can kill the script before its own timeout prints the required stderr message and exit 1 | File: skills/audit-prefix/SKILL.md:18 | Task: 2
[BLAKE] ⚪ "Previous" ignores `mode`, so an uncontrolled `--skip-probe` row becomes the creep baseline for the next probe run (and the reverse). This can raise false creep or hide real creep, and the finding does not say the two values were measured differently | File: skills/audit-prefix/scripts/audit_prefix.py:166 | Task: 0
[BLAKE] ⚪ `memory_bytes` looks for MEMORY.md under the encoded project path itself. Claude Code keys auto memory by git repository root, so for a `--project` that is a repo subdirectory or worktree the column silently reads 0 | File: skills/audit-prefix/scripts/audit_prefix.py:126 | Task: 0

B1: fail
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
- [BOB] 🟡 `_previous_row` accepts negative token counts from earlier versions. A previous value of -5 produces a false LOW finding with a negative growth percentage. Reject negative counts, preserve the existing zero-count behavior and add a regression case. | File: skills/audit-prefix/scripts/audit_prefix.py:167 | Task: 4
- [BOB] 🟡 Any string qualifies as a history timestamp, including an empty string or invalid date. Validate timestamps with the shared ISO parser and test fallback to the newest valid row. | File: skills/audit-prefix/scripts/audit_prefix.py:168 | Task: 4
- [BOB] 🟡 Deeply nested settings JSON raises an uncaught RecursionError after the paid probe. Catch it alongside ValueError, following lib/plugins.py:43, and test that the warning and history append survive. | File: skills/audit-prefix/scripts/audit_prefix.py:115 | Task: 4
- [BOB] 🟡 Text-mode buffering can decode invalid UTF-8 beyond the first valid assistant record and reject an otherwise usable measurement. Iterate over binary lines and decode each required line separately. Add a valid first record followed by an invalid UTF-8 byte. | File: skills/audit-prefix/scripts/audit_prefix.py:75 | Task: 4
- [BOB] 🟡 Fail-first replay found 15 of 49 touched cases passing against the previous revision. The trailing-garbage test also passes with the old whole-file reader. Retain compatibility cases and add a guarded iterator that fails on any read after the first assistant record. | File: skills/audit-prefix/scripts/test_audit_prefix.py:677 | Task: general
- [BOB] 🟡 Both symlink regression tests exercise only skip-probe mode and omit the resolved history key. Add a mocked live-probe case and assert that real and symlink paths share one history baseline. | File: skills/audit-prefix/scripts/test_audit_prefix.py:618 | Task: 4
- [BOB] 🟡 The new subprocess tests capture the production function before fixture replacement and introduce a second subprocess mock. Move them into test_probe.py, extend its existing mock with configurable output and assert DEVNULL in its command-line test. | File: skills/audit-prefix/scripts/test_audit_prefix.py:484 | Task: 4

VERIFY:
- (none)

KNOWN:
- [BOB] 🟡 Dispatch IDs 8f72130f and 7a54779d each have two completion records with conflicting elapsed times in both metrics files. Correcting duplicate completion recording belongs to the Autopilot metrics writer outside this PRD. | File: docs/dev/project-management/autopilot/dispatch-metrics.jsonl:267 | Task: general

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

Verdict: 10 findings
Tests: 1160 passed, 0 failed, 0 skipped (reused from last-verification.json at 50de142)
