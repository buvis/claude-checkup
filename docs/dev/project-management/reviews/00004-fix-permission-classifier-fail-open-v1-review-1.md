---
prd: docs/dev/project-management/prds/wip/00004-fix-permission-classifier-fail-open-v1.md
review: 1
date: 2026-12-24
head_sha: 19387d190683ad8cfe2c943b1a3f0a5a66aa6996
codex_thread_id: 01a2a890-b586-71b0-9b7c-bcce5650130f
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 5c857766
  carl: 03078d1d
---

# Review: 00004-fix-permission-classifier-fail-open-v1

Diff range: `6cdf30f3975ac7674a51830850fbddf84b67f64e..19387d190683ad8cfe2c943b1a3f0a5a66aa6996`

codex_rung_guard: not fired

## Review Summary

Reviewed: 2 completed tasks against PRD 00004. No critical or high finding.

- Alice, Blake and Bob (codex) completed.
- Carl failed twice with exit 1: backend copilot, model gemini-3.8-flash, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- The cycle was staged twice. The first staging used the wrong gate command (`uv run pytest`, which this repo cannot run) and dispatched no reviewer.
- The test counts were read by hand from the `dev/bin/release-checks` log. autopilot could not parse the pytest summary format, so it wrote no counts itself.
- Consolidation came from the script, with one manual merge: Alice's single line on two loose test asserts covers the same two defects as two Bob lines (R2 and R3). It was folded into them and their consensus raised.
- The fail-first replay lines were absorbed into the rows that name the same tests (finder `mech-check`).

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟡 | Newly reported bare grants can get the wrong file:line. `_find_line` returns the first quoted match anywhere in the file, so with a hooks `"matcher": "Bash"` above `permissions`, the CRITICAL bare-`Bash` finding points at the matcher (reproduced: line 5 instead of the allow entry). The title says `Bash(*)`, which is not in the file, so the line is the only locator. The design's claim that "line numbers stay correct" is false, and the tests use permissions-only fixtures so they cannot catch it. Start the search at the `"allow":` key and add a regression test with a matcher before `permissions`. | skills/audit-config/scripts/checks_permissions.py:119 | 1 | ALICE, BLAKE |
| R2 | [2/3] | 🟡 | The destructive-prefix regression test accepts every severity except HIGH, including silently dropped LOW. Assert MEDIUM for all three bounded commands. | skills/audit-config/scripts/test_checks.py:388 | 1 | ALICE, BOB |
| R3 | [2/3] | 🟡 | The trailing-newline test accepts any severity except LOW. Assert INFO to enforce the unmatched-grant contract. | skills/audit-config/scripts/test_checks.py:352 | 1 | ALICE, BOB |
| R4 | [1/3] | 🟡 | Prefix-wildcard grants on destructive tools (`Bash(rm*)`, `Bash(dd*)`, `Bash(shred*)`, `Bash(git*)`) grade INFO "unrecognized", not HIGH, although they are broader than `Bash(rm:*)`; `_bash_tool` splits only on space and colon, so the command word is `rm*` | skills/audit-config/scripts/checks_permissions.py:47 | 0 | BLAKE |
| R5 | [1/3] | 🟡 | Fail-open, outside the PRD's listed changes: a settings file that does not parse (for example a trailing comma) loads as `{}` and is skipped with no finding, so the audit can report clean while the file holds unrestricted grants | skills/audit-config/scripts/audit_config.py:32 | general | BLAKE |
| R6 | [1/3] | 🟡 | The telemetry assertion passes against the old code and no longer checks severity. Assert both the telemetry title and INFO severity on the same finding. Separately assert that `typo_key` reaches the report as INFO. | skills/audit-config/scripts/test_audit_config.py:23 | 2 | BOB, mech-check |
| R7 | [1/3] | 🟡 | Bare-tool tests check severity alone. Compare each complete classification tuple with its `Tool(*)` equivalent to protect the required reason and fix. | skills/audit-config/scripts/test_checks.py:376 | 1 | BOB |
| R8 | [1/3] | 🟡 | `_findings_per_entry` repeatedly scans findings and discards findings without matching line numbers. Compare the complete collection of `(line, severity)` pairs against the expected pairs to detect extra findings. | skills/audit-config/scripts/test_checks.py:331 | 1 | BOB |
| R9 | [1/3] | 🟡 | Two tests duplicate the five bare-tool grades. Define one `BARE_GRADES` mapping and reuse its entries in both tests. | skills/audit-config/scripts/test_checks.py:400 | 1 | BOB |
| R10 | [1/3] | ⚪ | A destructive tool called by path (`Bash(/bin/rm:*)`) grades MEDIUM "broad but bounded", the misleading result the PRD set out to remove for `rm` | skills/audit-config/scripts/checks_permissions.py:102 | 0 | BLAKE |
| R11 | [1/3] | ⚪ | `Read(//**)` (read the whole filesystem) and `Bash(:*)` grade only INFO, while bare `Read` and `Bash` grade CRITICAL | skills/audit-config/scripts/checks_permissions.py:21 | 0 | BLAKE |
| R12 | [1/3] | ⚪ | The scoped-write rule grades any two plain path segments LOW, so `Write(~/Library/LaunchAgents/**)` (a persistence directory) and `Write(~/git/**/src/**)` are dropped from the report | skills/audit-config/scripts/checks_permissions.py:27 | 0 | BLAKE |
| R13 | [1/3] | ⚪ | Malformed data crashes the whole audit: `"permissions": null` or a non-string allow entry raises AttributeError or TypeError instead of producing a finding | skills/audit-config/scripts/checks_permissions.py:127 | general | BLAKE |
| R14 | [1/3] | ⚪ | The design example still ends `_SCOPED_WRITE` with `$`. Replace it with `\Z` to match the accepted contract and implementation. | docs/dev/project-management/designs/00004-fix-permission-classifier-fail-open-v1-design.md:49 | 1 | BOB |
| R15 | [1/3] | ⚪ | The replay reports 15 passing cases against the base in `test_checks.py`. These cover preserved grades and empty inputs. The design expressly requires regression guards for unchanged behavior, so making those cases fail against the base is outside scope. | skills/audit-config/scripts/test_checks.py:239 | general | BOB, mech-check |
| R16 | [1/3] | ⚪ | `_NARROW` still uses `$`, so `Grep\n` qualifies as LOW and disappears from the report. The design explicitly requires preserving `_NARROW` unchanged. | skills/audit-config/scripts/checks_permissions.py:26 | 1 | BOB |

## Alice

[ALICE] 🟡 Newly reported bare grants can get the wrong file:line. `_find_line` returns the first quoted match anywhere in the file, so with a hooks `"matcher": "Bash"` above `permissions`, the CRITICAL bare-`Bash` finding points at the matcher (reproduced: line 5 instead of the allow entry). The title says `Bash(*)`, which is not in the file, so the line is the only locator. The design's claim that "line numbers stay correct" is false, and the tests use permissions-only fixtures so they cannot catch it. Start the search at the `"allow":` key and add a regression test with a matcher before `permissions`. | File: skills/audit-config/scripts/checks_permissions.py:119 | Task: 1
[ALICE] ⚪ Two new asserts are loose negatives that accept several outcomes. `!= "LOW"` for the trailing-newline entry should be `== "INFO"`, and `!= "HIGH"` for `rmdir`/`ddrescue`/`shredder` should be `== "MEDIUM"`. | File: skills/audit-config/scripts/test_checks.py:353 | Task: 1

R1: pass
R2: pass
R3: pass
R4: fail
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: pass
R13: pass

## Blake

[BLAKE] 🟡 Newly reported bare grants can cite the wrong line: `_find_line` takes the first quoted match anywhere in the file, so with a `"matcher": "Bash"` hook above `permissions`, the CRITICAL finding for bare `Bash` points at the hook (reproduced: line 5, not the allow entry), and its title says `Bash(*)`, which is not in the file | File: skills/audit-config/scripts/checks_permissions.py:121 | Task: 0
[BLAKE] 🟡 Prefix-wildcard grants on destructive tools (`Bash(rm*)`, `Bash(dd*)`, `Bash(shred*)`, `Bash(git*)`) grade INFO "unrecognized", not HIGH, although they are broader than `Bash(rm:*)`; `_bash_tool` splits only on space and colon, so the command word is `rm*` | File: skills/audit-config/scripts/checks_permissions.py:47 | Task: 0
[BLAKE] 🟡 Fail-open, outside the PRD's listed changes: a settings file that does not parse (for example a trailing comma) loads as `{}` and is skipped with no finding, so the audit can report clean while the file holds unrestricted grants | File: skills/audit-config/scripts/audit_config.py:32 | Task: general
[BLAKE] ⚪ A destructive tool called by path (`Bash(/bin/rm:*)`) grades MEDIUM "broad but bounded", the misleading result the PRD set out to remove for `rm` | File: skills/audit-config/scripts/checks_permissions.py:102 | Task: 0
[BLAKE] ⚪ `Read(//**)` (read the whole filesystem) and `Bash(:*)` grade only INFO, while bare `Read` and `Bash` grade CRITICAL | File: skills/audit-config/scripts/checks_permissions.py:21 | Task: 0
[BLAKE] ⚪ The scoped-write rule grades any two plain path segments LOW, so `Write(~/Library/LaunchAgents/**)` (a persistence directory) and `Write(~/git/**/src/**)` are dropped from the report | File: skills/audit-config/scripts/checks_permissions.py:27 | Task: 0
[BLAKE] ⚪ Malformed data crashes the whole audit: `"permissions": null` or a non-string allow entry raises AttributeError or TypeError instead of producing a finding | File: skills/audit-config/scripts/checks_permissions.py:127 | Task: general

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
- [BOB] 🟡 The telemetry assertion passes against the old code and no longer checks severity. Assert both the telemetry title and INFO severity on the same finding. Separately assert that `typo_key` reaches the report as INFO. | File: skills/audit-config/scripts/test_audit_config.py:23 | Task: 2
- [BOB] 🟡 Bare-tool tests check severity alone. Compare each complete classification tuple with its `Tool(*)` equivalent to protect the required reason and fix. | File: skills/audit-config/scripts/test_checks.py:376 | Task: 1
- [BOB] 🟡 The destructive-prefix regression test accepts every severity except HIGH, including silently dropped LOW. Assert MEDIUM for all three bounded commands. | File: skills/audit-config/scripts/test_checks.py:388 | Task: 1
- [BOB] 🟡 The trailing-newline test accepts any severity except LOW. Assert INFO to enforce the unmatched-grant contract. | File: skills/audit-config/scripts/test_checks.py:352 | Task: 1
- [BOB] 🟡 `_findings_per_entry` repeatedly scans findings and discards findings without matching line numbers. Compare the complete collection of `(line, severity)` pairs against the expected pairs to detect extra findings. | File: skills/audit-config/scripts/test_checks.py:331 | Task: 1
- [BOB] 🟡 Two tests duplicate the five bare-tool grades. Define one `BARE_GRADES` mapping and reuse its entries in both tests. | File: skills/audit-config/scripts/test_checks.py:400 | Task: 1
- [BOB] ⚪ The design example still ends `_SCOPED_WRITE` with `$`. Replace it with `\Z` to match the accepted contract and implementation. | File: docs/dev/project-management/designs/00004-fix-permission-classifier-fail-open-v1-design.md:49 | Task: 1

VERIFY:
- (none)

KNOWN:
- [BOB] ⚪ The replay reports 15 passing cases against the base in `test_checks.py`. These cover preserved grades and empty inputs. The design expressly requires regression guards for unchanged behavior, so making those cases fail against the base is outside scope. | File: skills/audit-config/scripts/test_checks.py:239 | Task: general
- [BOB] ⚪ `_NARROW` still uses `$`, so `Grep\n` qualifies as LOW and disappears from the report. The design explicitly requires preserving `_NARROW` unchanged. | File: skills/audit-config/scripts/checks_permissions.py:26 | Task: 1

R1: fail
R2: fail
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

Verdict: 16 findings
Tests: 161 passed, 0 failed, 0 skipped (suite run this cycle)
