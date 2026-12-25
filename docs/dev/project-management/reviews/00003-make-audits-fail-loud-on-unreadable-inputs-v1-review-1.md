---
prd: docs/dev/project-management/prds/wip/00003-make-audits-fail-loud-on-unreadable-inputs-v1.md
review: 1
date: 2026-12-25
head_sha: c05a3d55ebd1cd782abcf8828649fa15b3f8b0eb
codex_thread_id: 01a2aed3-94ea-7ee1-a6d4-fc30f0622053
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: cb958a70
  carl: be6f0252
---

# Review: 00003-make-audits-fail-loud-on-unreadable-inputs-v1

Diff range: `55a1893a50f7be1b09ef8681388ef62d575acbf1..c05a3d55ebd1cd782abcf8828649fa15b3f8b0eb`

codex_rung_guard: not fired

## Review Summary

Reviewed: all 7 tasks of PRD 00003. No critical finding. Five high findings: three go to rework (R1, R2, R5), two are deferred as limits that the design already accepted (R3, R4).

- Alice and Blake (native Claude agents) and Bob (codex, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **Consolidation was corrected model-side.** `consolidate_findings.py` merged two different defects of audit-claude-config Step 5 into one row, and left four shared findings in separate rows. The table below splits the first (R1, R6) and merges the others (R1, R3, R7, R8): 25 script rows became 22.
- The staged fail-first replay was skipped because the system `python3` has no pytest. It was run again with `uv run --no-project --python 3.14 --with pytest pytest`: 171 touched tests ran, 165 failed on the old code, 6 passed. The 6 are guards for unchanged behavior (R15).
- The orchestrator reproduced R2 and R5. An unsearchable directory raises PermissionError on Python 3.9 in both audits. On Python 3.14 the hook script gives a false CRITICAL "hook script not found".

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟠 | Tasks 1 and 7 omit the required `lib/tests/test_skipped_input_contract.py`. Add tests for the shared rule, every Step 5 verdict condition, sampled session paths and absent fields in fast mode. `lib/tests/test_cleanup_contract.py` already tests this kind of prose | skills/audit-claude-config/SKILL.md:81 | 7 | ALICE, BOB |
| R2 | [2/3] | 🟠 | The hook `is_file()` guard bypasses the new error handler when metadata access fails. An existing hook script inside an unsearchable directory aborts the audit with PermissionError on Python older than 3.14, and on 3.14 is reported as CRITICAL "hook script not found" with the advice to remove the dead hook entry, and is not listed in `scanned.skipped`. Handle metadata errors explicitly (the unreadable HIGH finding plus the skipped entry) and test through `check_hooks`, preserving the existing missing-script CRITICAL finding | skills/audit-config/scripts/checks_hooks.py:109 | 3 | BLAKE, BOB |
| R3 | [2/3] | 🟠 | An unreadable directory is dropped silently by every glob. Reproduced with chmod 000 on `projects/<p>`, which holds a CLAUDE.md with a GitHub token, a memory file and a session: audit_config gives 0 findings and empty skipped, audit_context gives no components and empty skipped, and analyze gives 0 sessions and sessions_unparseable 0. An unreadable `projects/` or `skills/` root does the same | skills/audit-config/scripts/checks_security.py:171 | general | BLAKE, BOB |
| R6 | [2/3] | 🟡 | Step 5 can still print "Setup is clean" after an audit ends in FAIL. Step 1 records FAIL for an errored audit. A FAIL audit has no findings or skip fields, so none of the four conditions matches, and all of its inputs are unread. Add "If any audit has status FAIL: say which audit failed and that its inputs were not read." | skills/audit-claude-config/SKILL.md:92 | 7 | ALICE, BLAKE |
| R7 | [2/3] | 🟡 | `_load_settings` rebuilds the Finding that `_report_unparseable` builds (skills/audit-config/scripts/checks_security.py:70). The once-per-file dedupe works only while the two copies stay identical in every field. Reuse the existing constructor and deduplicate skipped paths independently of the wording | skills/audit-config/scripts/audit_config.py:66 | 2 | ALICE, BOB |
| R8 | [2/3] | 🟡 | The same deeply nested `refuse_read` fixture is copied into three new test files (test_audit_config_skipped.py:59, test_checks_hooks_unreadable.py:33, test_checks_secrets_unreadable.py:36), and each file repeats the `config` fixture. Move them to skills/audit-config/scripts/conftest.py | skills/audit-config/scripts/test_checks_hooks_unreadable.py:33 | 3 | ALICE, BOB |
| R9 | [2/3] | ⚪ | The CHANGELOG says unparseable session files are "listed in one INFO finding", but the finding lists at most 10 paths. Say "counted, with up to 10 paths listed" | CHANGELOG.md:44 | 5 | ALICE, BOB |
| R4 | [1/3] | 🟠 | A broken or unreadable installed_plugins.json makes every plugin skill, agent and command vanish from the context audit with an empty `skipped`, so the totals are understated and the report looks complete. `read_installed_plugins` returns an empty dict and its docstring says "the caller reports that" (lib/plugins.py:38), but this caller does not. `load_skill_inventory` in audit-sessions (skills/audit-sessions/scripts/parser.py:320) drops all plugin skills in the same way | skills/audit-context/scripts/audit_context.py:116 | 6 | BLAKE |
| R5 | [1/3] | 🟠 | `claude_md.is_file()` can raise `PermissionError` before `_counts` handles it on supported Python versions before 3.14. The fallback also opens non-regular files, so a FIFO can block indefinitely. Use one guarded `stat()` to distinguish missing, inaccessible and non-regular paths. Read regular files once | skills/audit-context/scripts/audit_context.py:139 | 6 | BOB |
| R10 | [1/3] | 🟡 | `_counts` and `_split_frontmatter` repeat the same read-and-except ladder. Extract one `_read_text(path)` helper and call it from both | skills/audit-context/scripts/audit_context.py:42 | 6 | ALICE |
| R11 | [1/3] | 🟡 | audit-sessions still skips an unreadable or non-UTF-8 SKILL.md with a bare continue. The skill disappears from never_invoked and skill_unused with no finding, count or skipped entry | skills/audit-sessions/scripts/parser.py:333 | 5 | BLAKE |
| R12 | [1/3] | 🟡 | A broken .claude.json, .mcp.json, plugin.json or installed_plugins.json gets a HIGH finding but no `scanned.skipped` entry. A test locks the omission in (skills/audit-config/scripts/test_audit_config_skipped.py:318) | skills/audit-config/scripts/checks_security.py:70 | 2 | BLAKE |
| R13 | [1/3] | 🟡 | Python 3.9 silently drops self-referencing links ending in `CLAUDE.md` or `SKILL.md` during glob discovery. Enumerate the parent directories and inspect the named inputs explicitly. Restore the removed regression case for both paths | skills/audit-context/scripts/audit_context.py:141 | 6 | BOB |
| R14 | [1/3] | 🟡 | Hook deduplication compares the entire entry. Two reads of the same script with different errors produce two entries. Deduplicate by `file` and test repeated references with different errors | skills/audit-config/scripts/checks_hooks.py:71 | 3 | BOB |
| R15 | [1/3] | 🟡 | `test_readable_file_is_counted` and `test_healthy_components_keep_their_exact_cost_and_class` exercise unchanged successful reads and pass against the old implementation. Combine these controls with the unreadable-path assertions | skills/audit-context/scripts/test_audit_context_skipped.py:258 | 6 | BOB, mech-check |
| R16 | [1/3] | 🟡 | The oversized-integer test assumes that availability of `get_int_max_str_digits` means a 4301-digit integer is rejected. The configured limit can be higher or disabled. Set and restore a known limit for this test | skills/audit-config/scripts/test_audit_config_skipped.py:129 | 2 | BOB |
| R17 | [1/3] | 🟡 | The fail-first replay produced no results because its interpreter lacked pytest. Repeat it with the Python 3.14 environment and record which regression cases fail against the old implementation | N/A | general | BOB |
| R18 | [1/3] | ⚪ | The new sentence "`scanned.skipped` lists inputs that exist but were not scanned" overstates the list. A broken `.claude.json`, `.mcp.json` or plugin manifest gets only a HIGH finding. Name settings files, hook scripts and CLAUDE.md files in the sentence | skills/audit-config/SKILL.md:29 | 2 | ALICE |
| R19 | [1/3] | ⚪ | A context audit with a non-empty `skipped` still shows PASS in the Step 2 dashboard, and the report saved in Step 4 does not contain the skipped paths. Only the Step 5 chat output names them | skills/audit-claude-config/SKILL.md:35 | 7 | ALICE |
| R20 | [1/3] | ⚪ | One unreadable script used by N hooks produces N identical HIGH findings and inflates summary.HIGH, while skipped holds one entry | skills/audit-config/scripts/checks_hooks.py:73 | 3 | BLAKE |
| R21 | [1/3] | ⚪ | One session line with an integer over 4300 digits raises ValueError, which iter_jsonl_numbered and parse_session do not catch. The whole session audit crashes instead of counting that file as unparseable | skills/audit-sessions/scripts/parser.py:299 | 5 | BLAKE |
| R22 | [1/3] | ⚪ | `test_full_pipeline_minimal_fixture` spans 56 lines and the file is over 800 lines. Both limits were exceeded before this PRD | skills/audit-sessions/scripts/test_analyze.py:723 | 5 | BOB |

## Alice

Eight findings: R1, R6, R7, R8, R9, R10, R18, R19.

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

Eight findings: R2, R3, R4, R6, R11, R12, R20, R21.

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

Thirteen findings. FIX: R1, R2, R5, R7, R8, R9, R13, R14, R15, R16. VERIFY: R17 (done in this cycle, see the summary). KNOWN: R3 (raised at low), R22.

R1: fail
R2: fail
R3: pass
R4: fail
R6: pass
R7: fail
R8: pass
R9: fail
R10: fail
R11: pass
R12: fail
R13: fail

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Verification-check queue

No queue file. The one VERIFY item (R17) was run in this cycle.

Verdict: 22 findings
Tests: 1457 passed, 0 failed, 0 skipped (reused from last-verification.json at 6e6802f)
