---
prd: docs/dev/project-management/prds/wip/00001-add-safe-delete-remediation-to-claude-checkup-v1.md
review: 2
date: 2026-12-25
head_sha: 3f7e35531672d354e3991ee8bf5ebe9c0fc52fb7
codex_thread_id: 01a2ae97-a99c-7013-b56b-d83779acd5ff
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 66025e6c
  carl: cfb7e402
---

# Review: 00001-add-safe-delete-remediation-to-claude-checkup-v1

Diff range: `01d00f81bd254dd38fe34613d35e52c6044ef526..3f7e35531672d354e3991ee8bf5ebe9c0fc52fb7`

codex_rung_guard: not fired

## Review Summary

Reviewed: the cycle 1 rework (tasks 4 and 5) against PRD 00001. No critical or high finding is open. Neither Alice nor Bob re-raised a fixed cycle 1 finding.

- Alice and Blake (native Claude agents) and Bob (codex, inlined prompt, resumed thread) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **Consolidation was corrected model-side.** `consolidate_findings.py` left the disk-space finding of Alice and Bob in two rows. R1 merges them: 15 script rows became 14.
- Blake raised one high finding, the `Fix: {fix}` template of audit-claude-config. It is the finding deferred in cycle 1 (then medium), so the ledger dismissed it. It stays open as a deferred item and is listed below.
- R3 and R4 describe actions that the PRD's journal does not cover. The four journal kinds have no entry for them, so they are deferred, not discarded.
- The fail-first replay names one test, `test_consent_section_exists` (R8). It replaced the heading snapshot of cycle 1 and passes on the old code because the section already existed.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | ⚪ | The new sentence says a move frees no disk space until the trash root is emptied. This is wrong for an orphan project moved to `projects-archive/`, where emptying the trash root frees nothing. Say "until the trash root or `projects-archive/` copy is deleted" | skills/audit-filesystem/SKILL.md:73 | 4 | ALICE, BOB |
| R2 | [1/3] | 🟡 | The rework leaves two pieces of logic written twice: the table-row filter (lines 132 and 139) and the edit-instruction regex (lines 392 and 532, differing only by `(?<!no )`). Add one `section_rule_lines()` helper (section lines with table rows blanked) for `section_prose` and `section_blocks`, and one `EDIT_INSTRUCTION` constant for both edit-order tests | lib/tests/test_cleanup_contract.py:532 | 5 | ALICE |
| R3 | [1/3] | 🟡 | Removing an index line from `MEMORY.md` is an executed destructive edit, but it gets no backup and no journal line. Its only restore record is the text shown in chat, so after the session the journal's undo brings back the memory file without its index entry. The same gap covers the script's "Remove the stale pointer from MEMORY.md" fix. The spec requires one journal line with an undo command for every executed destructive action | skills/audit-filesystem/SKILL.md:67 | 2 | BLAKE |
| R4 | [1/3] | 🟡 | The backup and journal procedure is limited to `settings*.json`, `.claude.json`, `.mcp.json` and `warden.yaml`, and explicitly excludes `CLAUDE.md`. The audit emits CRITICAL "Remove the secret" fixes for `CLAUDE.md`, so an approved removal is irreversible and unlogged. MCP findings sourced from plugin `plugin.json` manifests (checks_security.py:132-135) also fall outside the list | skills/audit-config/SKILL.md:57 | 3 | BLAKE |
| R5 | [1/3] | 🟡 | `COPY_OUTCOME` accepts failure as proof of a successful copy. Both new backup tests accept “Confirm the copy failed and the backup exists.” Require affirmative success and existence together, or an explicit stop on either failure. | lib/tests/test_cleanup_contract.py:458 | 4 | BOB |
| R6 | [1/3] | 🟡 | The unused-destination test accepts “The final destination need not be unused before you move.” Require an affirmative prohibition against moving to an occupied destination. | lib/tests/test_cleanup_contract.py:536 | 4 | BOB |
| R7 | [1/3] | 🟡 | The exclusion test accepts “Do not use them for `chmod` fixes, but do use them for `CLAUDE.md` edits.” Bind each exclusion to its governing negation. | lib/tests/test_cleanup_contract.py:510 | 4 | BOB |
| R8 | [1/3] | 🟡 | The replay confirms `test_consent_section_exists` passes against the base. Its assertion duplicates the heading check already exercised by every section contract test. Remove the standalone test and retain the shared heading check. | lib/tests/test_cleanup_contract.py:159 | 5 | BOB, mech-check |
| R9 | [1/3] | ⚪ | "the `settings-backup` path named there" now sits two paragraphs below the conventions.md citation that "there" means, because the rework inserted the scoping paragraph between them. Write "named in that conventions file" | skills/audit-config/SKILL.md:63 | 4 | ALICE |
| R10 | [1/3] | ⚪ | Orphan projects may still go to `projects-archive/` as well as the trash root. The spec says other files and dirs move into the trash root at their config-relative path (`projects/x` to `<trash root>/projects/x`) and calls this the one trash contract. This leaves a second destination with no defined layout for later consumers | skills/audit-filesystem/SKILL.md:65 | 2 | BLAKE |
| R11 | [1/3] | ⚪ | The spec's trash-growth mitigation says the trash becomes one more channel audit-filesystem covers. No script or skill step measures or reports `_checkup_trash/`, and the only mitigation is a sentence that a move frees no space. This conflicts with the "no new scanning" non-goal, so the spec needs to settle it | skills/audit-filesystem/scripts/audit_filesystem.py:33 | general | BLAKE |
| R12 | [1/3] | ⚪ | Config edits have no post-edit check that the file still parses, and no instruction to restore the backup if it does not. A broken `settings.json` or `.claude.json` would be journaled as a successful `settings-edit` | skills/audit-config/SKILL.md:65 | 3 | BLAKE |
| R13 | [1/3] | ⚪ | The script still emits unquoted `rm -rf {path}` fix strings. With a space in `CLAUDE_CONFIG_DIR` or the home path, a pasted command deletes the wrong target. The safety relies entirely on the model rewriting them (same pattern at checks_plugins.py:45 and checks_projects.py:35). This predates the PRD | skills/audit-filesystem/scripts/checks_plugins.py:37 | general | BLAKE |
| R14 | [1/3] | ⚪ | Dispatch IDs `fb221945` and `8a61bebd` each have two completion records with conflicting elapsed times. The autopilot metrics writer owns this defect outside the cleanup PRD. | docs/dev/project-management/autopilot/dispatch-metrics.jsonl:435 | general | BOB |

### Auto-dismissed (ledger)

- [BLAKE] audit-claude-config Step 3 still says the `fix` field is usually ready to apply and renders `Fix: {fix}` verbatim, then Step 4 saves it to a report. The filesystem findings carry `rm -rf` for plugin caches and orphan projects, so the merged report gives copy-paste hard deletes with no journal. This contradicts reference/conventions.md:67-69, which says never to show them and names this skill. Step 3 has no override and no pointer to that rule; only the closing consent line changed (skills/audit-claude-config/SKILL.md:65): raised at high; settled deferral of cycle 1, the design limits this PRD to the citation line
- [BLAKE] A hard delete made on explicit user request (possibly user-authored content) can only be journaled as `delete` with undo `none (regenerable)`, which records a false fact in the audit trail. The spec mandates this string, so it is a spec gap carried into the contract (reference/conventions.md:117): raised at low; discarded in cycle 1, the PRD fixes the undo value of a delete line

## Alice

Three findings: R1, R2, R9.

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

Eight findings: R3, R4, R10, R11, R12, R13 and the two auto-dismissed ones.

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
B12: fail
B13: pass
B14: pass
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

Six findings. FIX: R1, R5, R6, R7, R8. VERIFY: none. KNOWN: R14.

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

## Verification-check queue

No queue file: the doubt lens emitted no VERIFY item, and cycle 1 left no queue.

Verdict: 14 findings
Tests: 1288 passed, 0 failed, 0 skipped (reused from last-verification.json at 7912db2)
