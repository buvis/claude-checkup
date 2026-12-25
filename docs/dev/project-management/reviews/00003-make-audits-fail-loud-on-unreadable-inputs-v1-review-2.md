---
prd: docs/dev/project-management/prds/wip/00003-make-audits-fail-loud-on-unreadable-inputs-v1.md
review: 2
date: 2026-12-25
head_sha: 9ac62f6808e06cdd77136497d4de425b09a9789f
codex_thread_id: 01a2aed3-94ea-7ee1-a6d4-fc30f0622053
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: e4b7a4df
  carl: 7e767680
---

# Review: 00003-make-audits-fail-loud-on-unreadable-inputs-v1

Diff range: `c05a3d55ebd1cd782abcf8828649fa15b3f8b0eb..9ac62f6808e06cdd77136497d4de425b09a9789f`

codex_rung_guard: not fired

## Review Summary

Incremental review of rework tasks 8 to 11. No critical finding. The one high row (R1) is the settled deferral R3 of cycle 1, raised again by the blind lens, so no unresolved high finding remains.

- Alice, Blake and Bob (codex, resumed thread, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **Consolidation was corrected model-side.** The script left two shared findings in separate rows (duplicated test helpers, untested ValueError branch). They are merged below: 18 script rows became 16.
- The script did not match R1 to the ledger because Blake cites another file (analyze.py) for the same defect. The match is the orchestrator's judgment.
- Bob's VERIFY item was run in this cycle: with the HEAD test files and the shared conftest on the old code, every file collects; 14 tests fail and 129 pass. The 14 failures are the new regression cases of tasks 8, 9 and 10.
- The two fail-first replay lines are absorbed in the rows that name the same tests (finder `mech-check`). The tests that pass on the old code pin prose and behavior that cycle 1 already had right.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [1/3] | 🟠 | Fail-open on unreadable directories. With `projects/<p>` or `projects/` at mode 000, the session, config-secrets and context audits all return empty results with `sessions_unparseable` 0 and `skipped` [], even with a `ghp_` token in that CLAUDE.md, because `glob` swallows PermissionError (reproduced; same lines cover checks_security.py:171 and audit_context.py:151) | skills/audit-sessions/scripts/analyze.py:545 | general | BLAKE |
| R2 | [2/3] | 🟡 | The new test copies `normalize`, `heading_lines` and `split_blocks` verbatim from lib/tests/test_cleanup_contract.py:98. Replace the three definitions with `from test_cleanup_contract import heading_lines, normalize, split_blocks`, or move them to a shared lib/tests helper | lib/tests/test_skipped_input_contract.py:14 | 8 | ALICE, BOB |
| R3 | [2/3] | 🟡 | The new `ValueError` branch for invalid hook paths has no regression test. Inject `ValueError` through `refuse_stat` and assert the intended CRITICAL missing-script finding with no skipped entry. | skills/audit-config/scripts/checks_hooks.py:116 | 9 | ALICE, BOB |
| R4 | [1/3] | 🟡 | The rework added a `config` fixture to skills/audit-config/scripts/conftest.py:25, but this file still defines an identical one that shadows it. Delete the local fixture | skills/audit-config/scripts/test_audit_config.py:18 | 11 | ALICE |
| R5 | [1/3] | 🟡 | An existing but unreadable `warden-audit.jsonl.1` is silently ignored, so audit-config emits a LOW "permission has no usage in the warden audit log" for a command recorded only in that file (reproduced). An unreadable live log is reported as "usage telemetry absent". Neither case is listed in `scanned.skipped` | skills/audit-config/scripts/checks_permissions.py:247 | general | BLAKE |
| R6 | [1/3] | 🟡 | An unreadable directory under `plugins/cache` crashes audit-context with PermissionError from an unguarded `iterdir`, instead of listing the path in `skipped` and reporting the rest (reproduced) | lib/plugins.py:68 | general | BLAKE |
| R7 | [1/3] | 🟡 | The Step 5 tests accept replacing `or` with `and` between the config and context skip conditions. Both pattern groups would still match, allowing a clean verdict when only one audit skipped inputs. Assert the disjunction explicitly and require the FAIL condition to start with `If any audit has status FAIL`. | lib/tests/test_skipped_input_contract.py:81 | 8 | BOB, mech-check |
| R8 | [1/3] | 🟡 | `lock_dir` skips five cases under root, including repeated references, omitted `skipped` and mixed accessible and missing scripts. Use `refuse_stat` for those behavioral tests and retain one real permission test. Remove the redundant filename parameterization. | skills/audit-config/scripts/test_checks_hooks_unreadable.py:28 | 9 | BOB |
| R9 | [1/3] | 🟡 | The metadata-error test claims the neighboring script is scanned, but a healthy script produces no finding whether scanned or ignored. Put the neighbor after the failing script and assert that its read occurs. | skills/audit-config/scripts/test_checks_hooks_unreadable.py:328 | 9 | BOB |
| R10 | [1/3] | 🟡 | The absent-file case compares two runs with identical inputs. Both could include a spurious zero-token global component and still pass. Assert that the global label is absent and use `_record_opens` to require zero open attempts for missing and dangling paths. | skills/audit-context/scripts/test_audit_context.py:221 | 10 | BOB, mech-check |
| R11 | [1/3] | 🟡 | `added[0]["tokens"] >= words` accepts a constant estimate of 900 for both fixtures, despite the stated scaling requirement. Assert the expected token counts of 39 and 1170 for the two inputs. | skills/audit-context/scripts/test_audit_context.py:248 | 10 | BOB |
| R12 | [1/3] | ⚪ | `_load_settings` imports the private `_report_unparseable` from `checks_security`, the only underscore-prefixed cross-module import in non-test code. Rename it to `report_unparseable` | skills/audit-config/scripts/audit_config.py:54 | 9 | ALICE |
| R13 | [1/3] | ⚪ | 0-byte session files are excluded from `sessions_unparseable` although `parse_session` returns None for them. The spec says to count every such None | skills/audit-sessions/scripts/analyze.py:555 | general | BLAKE |
| R14 | [1/3] | ⚪ | A wrongly typed hooks block (for example `hooks.PreToolUse` as an object, not a list) is skipped with no finding and no `skipped` entry, so a curl-pipe-to-sh hook inside it yields a clean config report (reproduced) | skills/audit-config/scripts/checks_hooks.py:39 | general | BLAKE |
| R15 | [1/3] | ⚪ | A non-object `mcpServers` produces an INFO "not scanned" finding with no `skipped` entry, so audit-claude-config Step 5 can still print "Setup is clean" over it | skills/audit-config/scripts/checks_security.py:163 | general | BLAKE |
| R16 | [1/3] | ⚪ | The incremental replay reports one test file that failed collection. Identify it with `pytest --collect-only` against the overlaid base, supply any required shared fixtures and replay its regression cases to distinguish assertion failures from collection errors. | N/A | general | BOB |

### Auto-dismissed (ledger)

- [BLAKE] 🟠 A corrupt or unreadable `installed_plugins.json` makes audit-context drop every plugin skill, agent and command, so totals fall and `skipped` stays [] (reproduced: 2 components become 0). `read_installed_plugins` returns {} and says the caller reports it, but this caller does not | File: skills/audit-context/scripts/audit_context.py:117 — the approved design puts the lib/plugins.py manifest reader outside the five sites of this PRD; the config audit reports the broken manifest as HIGH
- [BLAKE] 🟡 A broken `.claude.json`, `.mcp.json`, `installed_plugins.json` or `plugin.json` gets a HIGH finding but no `scanned.skipped` entry (reproduced: `skipped` []). This breaks the success metric "a `skipped` entry everywhere" and the new conventions rule, and audit-claude-config Step 5 never names these as unread inputs | File: skills/audit-config/scripts/checks_security.py:85 — single-voice; the design limits scanned.skipped to settings files, hook scripts and CLAUDE.md files
- [BLAKE] 🟡 audit-sessions silently drops an unreadable `SKILL.md` from the skill inventory (bare `continue`), and a broken `installed_plugins.json` silently removes all plugin skills. `never_invoked` and `skill_unused` then look clean over unread input, with no count and no finding (reproduced with a mode-000 SKILL.md) | File: skills/audit-sessions/scripts/parser.py:333 — single-voice
- [BLAKE] 🟡 The orchestrator grades "PASS = no findings". audit-context has no findings array, so a run with a non-empty `skipped` list shows PASS in the dashboard. The saved report (Step 4: dashboard plus remediation plan) also omits the unread paths | File: skills/audit-claude-config/SKILL.md:34 — single-voice
- [BLAKE] ⚪ One unreadable hook script referenced by two hooks yields two identical HIGH findings (one `skipped` entry). The spec says one HIGH finding per unreadable script (reproduced) | File: skills/audit-config/scripts/checks_hooks.py:129 — single-voice
- [BLAKE] ⚪ A single transcript line with a non-object `message`, or very deep nesting, crashes the whole session audit (AttributeError or RecursionError) instead of counting that file in `sessions_unparseable` (reproduced) | File: skills/audit-sessions/scripts/parser.py:299 — single-voice

## Alice

[ALICE] 🟡 The new test copies `normalize`, `heading_lines` and `split_blocks` verbatim from lib/tests/test_cleanup_contract.py:98. Replace the three definitions with `from test_cleanup_contract import heading_lines, normalize, split_blocks`, or move them to a shared lib/tests helper | File: lib/tests/test_skipped_input_contract.py:14 | Task: 8
[ALICE] 🟡 The rework added a `config` fixture to skills/audit-config/scripts/conftest.py:25, but this file still defines an identical one that shadows it. Delete the local fixture | File: skills/audit-config/scripts/test_audit_config.py:18 | Task: 11
[ALICE] ⚪ `_load_settings` imports the private `_report_unparseable` from `checks_security`, the only underscore-prefixed cross-module import in non-test code. Rename it to `report_unparseable` | File: skills/audit-config/scripts/audit_config.py:54 | Task: 9
[ALICE] ⚪ No test covers the `ValueError` arm of the new `stat()` guard (a hook command with a NUL byte in the script path). Removing that arm would leave the tests green and let such a command crash the audit. Add a `check_hooks` case that expects the existing "hook script not found" finding | File: skills/audit-config/scripts/checks_hooks.py:116 | Task: 9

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

[BLAKE] 🟠 Fail-open on unreadable directories. With `projects/<p>` or `projects/` at mode 000, the session, config-secrets and context audits all return empty results with `sessions_unparseable` 0 and `skipped` [], even with a `ghp_` token in that CLAUDE.md, because `glob` swallows PermissionError (reproduced; same lines cover checks_security.py:171 and audit_context.py:151) | File: skills/audit-sessions/scripts/analyze.py:545 | Task: general
[BLAKE] 🟠 A corrupt or unreadable `installed_plugins.json` makes audit-context drop every plugin skill, agent and command, so totals fall and `skipped` stays [] (reproduced: 2 components become 0). `read_installed_plugins` returns {} and says the caller reports it, but this caller does not | File: skills/audit-context/scripts/audit_context.py:117 | Task: general
[BLAKE] 🟡 An existing but unreadable `warden-audit.jsonl.1` is silently ignored, so audit-config emits a LOW "permission has no usage in the warden audit log" for a command recorded only in that file (reproduced). An unreadable live log is reported as "usage telemetry absent". Neither case is listed in `scanned.skipped` | File: skills/audit-config/scripts/checks_permissions.py:247 | Task: general
[BLAKE] 🟡 A broken `.claude.json`, `.mcp.json`, `installed_plugins.json` or `plugin.json` gets a HIGH finding but no `scanned.skipped` entry (reproduced: `skipped` []). This breaks the success metric "a `skipped` entry everywhere" and the new conventions rule, and audit-claude-config Step 5 never names these as unread inputs | File: skills/audit-config/scripts/checks_security.py:85 | Task: general
[BLAKE] 🟡 audit-sessions silently drops an unreadable `SKILL.md` from the skill inventory (bare `continue`), and a broken `installed_plugins.json` silently removes all plugin skills. `never_invoked` and `skill_unused` then look clean over unread input, with no count and no finding (reproduced with a mode-000 SKILL.md) | File: skills/audit-sessions/scripts/parser.py:333 | Task: general
[BLAKE] 🟡 The orchestrator grades "PASS = no findings". audit-context has no findings array, so a run with a non-empty `skipped` list shows PASS in the dashboard. The saved report (Step 4: dashboard plus remediation plan) also omits the unread paths | File: skills/audit-claude-config/SKILL.md:34 | Task: general
[BLAKE] 🟡 An unreadable directory under `plugins/cache` crashes audit-context with PermissionError from an unguarded `iterdir`, instead of listing the path in `skipped` and reporting the rest (reproduced) | File: lib/plugins.py:68 | Task: general
[BLAKE] ⚪ One unreadable hook script referenced by two hooks yields two identical HIGH findings (one `skipped` entry). The spec says one HIGH finding per unreadable script (reproduced) | File: skills/audit-config/scripts/checks_hooks.py:129 | Task: general
[BLAKE] ⚪ A single transcript line with a non-object `message`, or very deep nesting, crashes the whole session audit (AttributeError or RecursionError) instead of counting that file in `sessions_unparseable` (reproduced) | File: skills/audit-sessions/scripts/parser.py:299 | Task: general
[BLAKE] ⚪ 0-byte session files are excluded from `sessions_unparseable` although `parse_session` returns None for them. The spec says to count every such None | File: skills/audit-sessions/scripts/analyze.py:555 | Task: general
[BLAKE] ⚪ A wrongly typed hooks block (for example `hooks.PreToolUse` as an object, not a list) is skipped with no finding and no `skipped` entry, so a curl-pipe-to-sh hook inside it yields a clean config report (reproduced) | File: skills/audit-config/scripts/checks_hooks.py:39 | Task: general
[BLAKE] ⚪ A non-object `mcpServers` produces an INFO "not scanned" finding with no `skipped` entry, so audit-claude-config Step 5 can still print "Setup is clean" over it | File: skills/audit-config/scripts/checks_security.py:163 | Task: general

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
B14: fail
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

FIX:
[BOB] 🟡 The Step 5 tests accept replacing `or` with `and` between the config and context skip conditions. Both pattern groups would still match, allowing a clean verdict when only one audit skipped inputs. Assert the disjunction explicitly and require the FAIL condition to start with `If any audit has status FAIL`. | File: lib/tests/test_skipped_input_contract.py:81 | Task: 8
[BOB] 🟡 `normalize`, `heading_lines` and `split_blocks` duplicate the existing helpers in `test_cleanup_contract.py`. Move the shared helpers into one test utility module and pass the parsed blocks to `clean_index` to avoid reading Step 5 twice. | File: lib/tests/test_skipped_input_contract.py:14 | Task: 8
[BOB] 🟡 The new `ValueError` branch for invalid hook paths has no regression test. Inject `ValueError` through `refuse_stat` and assert the intended CRITICAL missing-script finding with no skipped entry. | File: skills/audit-config/scripts/checks_hooks.py:116 | Task: 9
[BOB] 🟡 `lock_dir` skips five cases under root, including repeated references, omitted `skipped` and mixed accessible and missing scripts. Use `refuse_stat` for those behavioral tests and retain one real permission test. Remove the redundant filename parameterization. | File: skills/audit-config/scripts/test_checks_hooks_unreadable.py:28 | Task: 9
[BOB] 🟡 The metadata-error test claims the neighboring script is scanned, but a healthy script produces no finding whether scanned or ignored. Put the neighbor after the failing script and assert that its read occurs. | File: skills/audit-config/scripts/test_checks_hooks_unreadable.py:328 | Task: 9
[BOB] 🟡 The absent-file case compares two runs with identical inputs. Both could include a spurious zero-token global component and still pass. Assert that the global label is absent and use `_record_opens` to require zero open attempts for missing and dangling paths. | File: skills/audit-context/scripts/test_audit_context.py:221 | Task: 10
[BOB] 🟡 `added[0]["tokens"] >= words` accepts a constant estimate of 900 for both fixtures, despite the stated scaling requirement. Assert the expected token counts of 39 and 1170 for the two inputs. | File: skills/audit-context/scripts/test_audit_context.py:248 | Task: 10

VERIFY:
[BOB] ⚪ The incremental replay reports one test file that failed collection. Identify it with `pytest --collect-only` against the overlaid base, supply any required shared fixtures and replay its regression cases to distinguish assertion failures from collection errors. | File: N/A | Task: general

KNOWN:
- (none)

R1: fail
R2: fail
R3: fail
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

## Verification-check queue

No queue file. The one VERIFY item was run in this cycle.

Verdict: 16 findings
Tests: 1488 passed, 0 failed, 0 skipped (reused from last-verification.json at 3a31684)
