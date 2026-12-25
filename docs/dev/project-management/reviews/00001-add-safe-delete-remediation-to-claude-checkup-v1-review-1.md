---
prd: docs/dev/project-management/prds/wip/00001-add-safe-delete-remediation-to-claude-checkup-v1.md
review: 1
date: 2026-12-25
head_sha: 01d00f81bd254dd38fe34613d35e52c6044ef526
codex_thread_id: 01a2ae97-a99c-7013-b56b-d83779acd5ff
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: fb221945
  carl: 8a61bebd
---

# Review: 00001-add-safe-delete-remediation-to-claude-checkup-v1

Diff range: `11485dc0b7d7fa71eb3bee8a41d336863b384b60..01d00f81bd254dd38fe34613d35e52c6044ef526`

codex_rung_guard: not fired

## Review Summary

Reviewed: 3 completed tasks against PRD 00001. No critical finding, 3 high findings.

- Alice and Blake (native Claude agents) and Bob (codex, inlined prompt) completed. Context pack: ok. The batch's codex probe reads "unhealthy" because codex cannot start its own sandbox here; the inlined prompt needs no shell, so the codex review itself worked and no Claude fallback ran.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The native gemini CLI is not installed. The diff has no UI.
- **Consolidation was corrected model-side.** `consolidate_findings.py` left four pairs of paraphrases in separate rows. The table below merges them: the audit-config scope (Alice, Blake), the duplicated test helpers (Alice, Bob), the heading snapshot (Alice, Bob, and the fail-first replay) and the disk-space claim (Alice, Blake). 21 script rows became 17.
- R1 takes the highest severity given. Blake rated it high; Alice rated it low, and Bob listed it as KNOWN because the design review had logged it as a non-blocker.
- The replay reports 16 tests that pass against the pre-change code. Those that guard existing consent bullets, confirmations and INFO findings pass by design. The heading snapshot does not need to exist and is R6.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/3] | 🟠 | The removed `MEMORY.md` index line is not recorded anywhere, so "re-add that line" after an undo cannot be done exactly. Tell the agent to quote the removed line verbatim to the user | skills/audit-filesystem/SKILL.md:68 | 2 | ALICE, BLAKE, BOB |
| R2 | [3/3] | 🟡 | The orphan-project bullet hardcodes `~/.claude/projects-archive/`. With `CLAUDE_CONFIG_DIR` set, the project config moves into the wrong tree, because the substitution in conventions.md covers only the paths listed there. Write it relative to the config dir | skills/audit-filesystem/SKILL.md:65 | 2 | ALICE, BLAKE, BOB |
| R3 | [2/3] | 🟡 | The Step 3 template still renders `Fix: {fix}`, so the saved merged report can carry the `rm -rf` strings that conventions.md says are never shown for restorable items. The design doc noted this and limited the edit to the citation line, so it is a follow-up | skills/audit-claude-config/SKILL.md:64 | 3 | ALICE, BLAKE |
| R4 | [2/3] | 🟡 | Step 3 says "For each approved change", so the settings backup, edit and `settings-edit` procedure also covers fixes that edit no settings.json (`chmod +x` on a hook script, secret removal from CLAUDE.md). The agent would back up and journal an unrelated settings file, or report a backup that holds the CLAUDE.md secret when none exists. Scope it to settings-file edits and say whether `.mcp.json` and `.claude.json` count, because MCP secret fixes edit them. The same goes for the warden.yaml fix | skills/audit-config/SKILL.md:57 | 3 | ALICE, BLAKE |
| R5 | [2/3] | 🟡 | The test file implements the same logic twice: `section_lines`/`step_lines` slice the body under a heading, and `section_blocks`/`step_blocks` split it into bullets and paragraphs. Use one heading-slice helper that takes the path and heading prefix, plus one block splitter, with table rows blanked first for the conventions case | lib/tests/test_cleanup_contract.py:245 | general | ALICE, BOB |
| R6 | [2/3] | 🟡 | `test_shared_contract_sections_are_kept_in_order` pins the whole `##` heading list of conventions.md, which the contract does not require. A later PRD that adds a section would fail it, so assert only that the consent section exists. The half-the-rules threshold in `test_rules_are_not_a_word_list_in_one_bullet` is arbitrary too | lib/tests/test_cleanup_contract.py:154 | 1 | ALICE, BOB, mech-check |
| R7 | [2/3] | ⚪ | Step 4 never says that a move frees no disk space until the trash root is emptied, and no script sweeps the trash root. The skill still advertises "Reclaim disk" and the findings carry "reclaims N" sizes, so add one sentence to Step 4 | skills/audit-filesystem/SKILL.md:63 | 2 | ALICE, BLAKE |
| R8 | [1/3] | 🟠 | A failed `cp -p` can leave a partial backup that passes the existence check. Require a successful copy and an existing backup before editing. Apply the same gate in audit-config Step 3 and test it. | reference/conventions.md:83 | general | BOB |
| R9 | [1/3] | 🟠 | A timestamped destination can itself be an existing directory. `mv -n` can then move the source inside it while both success checks pass, producing an incorrect undo path. Require an unused final destination before moving. | reference/conventions.md:79 | 1 | BOB |
| R10 | [1/3] | 🟡 | The spec requires an append-only journal, but the contract never says append-only, never forbids rewriting or truncating the file, and does not say how to append. Line 119 only mentions a failed "append". An agent that rewrites the file with an edit or write tool can lose all earlier undo records, and no contract test checks this | reference/conventions.md:118 | 1 | BLAKE |
| R11 | [1/3] | 🟡 | The journal instructions omit the design's final step to report the lines written. Explicitly require appending one line per successful action and reporting the appended lines. Pin both requirements in the contract tests. | reference/conventions.md:118 | 1 | BOB |
| R12 | [1/3] | 🟡 | The edit-order test accepts the word `edit` in “No backup, no edit.” Removing the actual edit instruction therefore leaves the test green. Match the affirmative edit instruction in its own numbered step. | lib/tests/test_cleanup_contract.py:402 | 3 | BOB |
| R13 | [1/3] | 🟡 | The report test accepts the reversed instruction “Show `rm -rf` instead of the move.” Require the move as the displayed replacement and the destructive command as the rejected alternative. | lib/tests/test_cleanup_contract.py:322 | 2 | BOB |
| R14 | [1/3] | ⚪ | The contract rule "Skills, hooks, rules become `.disabled`" is never stated outright. The bullets only say how to disable them, and "Move everything else" leaves the reader to infer that these three are not moved | reference/conventions.md:70 | 1 | ALICE |
| R15 | [1/3] | ⚪ | audit-authoring cites the consent boundary by the relative path `reference/conventions.md`, which may not resolve from a user's working directory. Its "consolidations" can delete skill or rule files, and those deletions could then skip soft delete and the journal | skills/audit-authoring/SKILL.md:95 | general | BLAKE |
| R16 | [1/3] | ⚪ | PRD gap: a hard delete on explicit user request is journaled as `delete` with undo `none (regenerable)`, even when the item was not regenerable, so the record is false | reference/conventions.md:116 | general | BLAKE |
| R17 | [1/3] | ⚪ | A failed guarded undo can also indicate a missing backup or a failed move. The design explicitly mandates the occupied-path diagnosis, so correcting it requires a contract revision. | reference/conventions.md:123 | general | BOB |

## Alice

Eight findings: R1, R2, R3, R4, R5, R6, R7, R14. All twelve consensus rules (R1 to R4, R6 to R13 of the rubric): pass.

## Blake

Eight findings: R1, R2, R3, R4, R7, R10, R15, R16. Rules B1, B12 and B14: fail. The other sixteen: pass.

## Bob

Ten findings: R1, R2, R5, R6, R8, R9, R11, R12, R13, R17. Buckets: FIX eight, VERIFY none, KNOWN two (R1, R17). Rubric rules R1, R2, R4, R9 and R10: fail. The other seven: pass.

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Verification-check queue

No queue file: the doubt lens emitted no VERIFY item.

Verdict: 17 findings
Tests: 1280 passed, 0 failed, 0 skipped (reused from last-verification.json at d943203)
