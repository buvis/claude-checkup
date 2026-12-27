---
prd: docs/dev/project-management/prds/wip/00018-fix-audit-accuracy-and-add-dimensions-v1.md
review: 2
date: 2026-12-27
head_sha: 2176cd72cc60a81219919be7f14a775b0034e8b8
codex_thread_id: 01a2b946-230b-7b50-9840-2d80b9f18e9e
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 7b152685
  carl: 7d81b56c
---

# Review: 00018-fix-audit-accuracy-and-add-dimensions-v1

Diff range: `3d42fc92c977b9717b2a98ff8add379325af87fb..2176cd72cc60a81219919be7f14a775b0034e8b8`

codex_rung_guard: not fired

## Review Summary

Reviewed: 7 completed tasks (incremental: the rework of cycle 1, task 7)
PRDs checked: 00018-fix-audit-accuracy-and-add-dimensions-v1

### Agent Status

- Alice: available
- Blake: available
- Bob: available (codex, inlined prompt)
- Carl: unavailable. The copilot backend exited 1 twice (first run and the one retry): `Model "gemini-3.8-flash" is not available.` The diff holds no UI code.

Context pack: ok. Consolidation: script. No reviewer raised cycle 1's two fixed findings (the named pipe hang and the CHANGELOG check inside `dead_references`) again.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟡 | The named-pipe test asserts only exit 0 and `audit == "authoring"`, not the unreadable note. No other test gives settings.json as a non-regular file, so a change that silently skips its deny rules would pass. Assert the expected INFO title for each parametrized case | skills/audit-authoring/scripts/test_authoring_run.py:437 | 7 | ALICE, BOB |
| R2 | [1/3] | 🟡 | The listing budget check is skipped without saying so when `permissions` or `permissions.deny` has the wrong shape, or settings.json is unreadable. The only note says deny rules are not checked. Reproduced: `{"permissions": null, "skillListingBudgetFraction": 0.0001}` with an over-budget description gave no budget finding | skills/audit-authoring/scripts/check_authoring.py:421 | R8d | BLAKE |
| R3 | [1/3] | 🟡 | An unreadable SKILL.md drops the dead-path, script and denied-command checks without saying so. The only note is "1 skill descriptions unreadable, not counted", with no file name. Reproduced with mode 000 and a dead path in the body. reference/conventions.md:53 says an unreadable input is never dropped silently | skills/audit-authoring/scripts/check_authoring.py:68 | general | BLAKE |
| R4 | [1/3] | 🟡 | The module-level `_changelog_findings` import prevents both test modules from collecting against the previous revision. Move the import inside the changelog test so the FIFO regression tests can execute against the old implementation. | skills/audit-authoring/scripts/test_authoring_checks.py:13 | 7 | BOB |
| R5 | [1/3] | 🟡 | `_changelog_findings` creates a list and appends at most one finding. Return `[]` when the changelog is absent and return `[Finding(...)]` otherwise. | skills/audit-authoring/scripts/check_authoring.py:183 | 7 | BOB |
| R6 | [1/3] | ⚪ | The exported interface differs from the PRD. `non_executable_scripts` does not return the LOW for CHANGELOG.md (a direct call returns `[]`; a private `_changelog_findings` emits it, so the CLI output is still right). It also takes an extra `plugin_root` parameter | skills/audit-authoring/scripts/check_authoring.py:212 | R4 | BLAKE |
| R7 | [1/3] | ⚪ | A non-executable script run by path as `$HOME/.claude/skills/<name>/scripts/x.sh` is not flagged, because any `$` left in the first word rejects it. The PRD asks to flag a first token whose path ends in `scripts/<name>` | skills/audit-authoring/scripts/check_authoring.py:204 | R4 | BLAKE |
| R8 | [1/3] | ⚪ | Extra behavior not in the PRD: SKILL.md tells the model to drop HIGH dead-path hits by paragraph judgment. A bare `reference/conventions.md` hit (the R1 defect class) is not protected from being dropped, because only `${CLAUDE_PLUGIN_ROOT}` hits are | skills/audit-authoring/SKILL.md:73 | general | BLAKE |
| R9 | [1/3] | ⚪ | Dispatch IDs `465e1775` and `4fcbb9f1` each have two completion records with conflicting durations. The workflow generates these metrics outside the authoring audit's scope. | docs/dev/project-management/autopilot/dispatch-metrics.jsonl:1246 | general | BOB |

### Auto-dismissed (ledger)

- [BLAKE] 🟡 Only blanket deny rules (`Bash(word:*)`, `Bash(word *)`, `Bash(word*)`) are read, but the PRD says `Bash(<word>...)` entries. An instruction blocked by a prefix rule such as `Bash(rm -rf:*)` or a force-push rule is never reported. The narrowing avoids flagging every use of the first word, but leaves this R8b case uncovered. The test at skills/audit-authoring/scripts/test_authoring_checks.py:578 pins it | File: skills/audit-authoring/scripts/check_authoring.py:43 — single-voice; the reviewed design ignores exact and argument-scoped rules on purpose

## Alice

One finding: R1.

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

Five findings in the table: R2, R3, R6, R7, R8. One more was dismissed by the ledger.

B1, B3, B6, B7: fail. All other B rules: pass.

## Bob

Four findings: R1, R4, R5, R9.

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

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

VERIFY bucket: none, so no check is queued.

## Mechanical checks

- Tautological shapes: none in 61 test functions.
- Fail-first replay: neither test file could be collected against the base, because both import `_changelog_findings`, which is new (see R4).

The gate command prints no `PASS/FAIL/SKIP/EXIT` line, so `review-stage` recorded no counts. The counts below come from the pytest summary in this cycle's gate log (`dev/bin/release-checks`, exit 0).

Verdict: 9 findings
Tests: 3331 passed (suite run this cycle)
