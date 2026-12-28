---
prd: docs/dev/project-management/prds/wip/00038-correct-release-notes-before-release-v1.md
review: 1
date: 2026-12-28
head_sha: 97e7394bda44b600f853914129a9da43026fb387
codex_thread_id: 01a2bc05-242c-7cb2-a272-208993e0d7ce
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 4790146b
  carl: dcc477c3
---

# Review: 00038-correct-release-notes-before-release-v1

Diff range: `45d7aff7a7d04507b7204e829ad0780dafbd9e68..97e7394bda44b600f853914129a9da43026fb387`

codex_rung_guard: not fired

## Review Summary

Reviewed: 8 completed tasks (full review)
PRDs checked: 00038-correct-release-notes-before-release-v1

### Agent Status

- Alice: available
- Blake: available
- Bob: available (codex, inlined prompt)
- Carl: unavailable. The copilot backend exited 1 twice (first run and the one retry): `Model "gemini-3.8-flash" is not available.` The diff holds no UI code.

Context pack: ok. Consolidation: script. The script folded Blake's separate low finding on CHANGELOG.md:78 into R3; its text is kept under Blake below.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/3] | ⚪ | The new paragraph drops the backticks around `scripts/`, `references/`, `reference/` and `assets/` that the PRD's exact text has; this looks deliberate (commit 778080c, since the check script would report those code spans as missing paths), so keep it and record the deviation rather than restore them | skills/audit-authoring/SKILL.md:70 | 6 | ALICE, BLAKE, BOB |
| R2 | [2/3] | 🟡 | The release note still says the non-executable finding comes "with the `chmod +x` command that fixes it", but task 7 now replaces that command for every plugin skill with "report it to the source repo of the plugin" (skills/audit-authoring/scripts/check_authoring.py:483-486), so the line promises more than the code does; limit it to personal skills and say that plugin skill findings point to the plugin's source repo | CHANGELOG.md:13 | 7 | ALICE, BOB |
| R3 | [1/3] | 🟡 | Must-have "no changelog entry for a fault 0.2.2 did not have" is not met: the entry says wrapped text, escaped quotes and quoted brackets no longer hide problems in other fields, but v0.2.2 used PyYAML, which parses all three and checked the other fields (confirmed with yaml.safe_load); its "a stray line between fields is now an error" was also already an error in 0.2.2 | CHANGELOG.md:75 | 1 | BLAKE |
| R4 | [1/3] | 🟡 | The plugin regression test covers three of four finding types. Add a denied command and assert that its finding also directs users to the source repo. | skills/audit-authoring/scripts/test_authoring_run.py:331 | 7 | BOB |
| R5 | [1/3] | 🟡 | The nesting test passes against the previous implementation. This is expected because task 8 changes the test fixture only. Changing production parser behavior is outside scope. | skills/audit-context/scripts/test_audit_context_components.py:512 | 8 | BOB, mech-check |
| R6 | [1/3] | ⚪ | The entry names "a missing shared `lib/`" as a fixed traceback, but the v0.2.2 validate_skill.py imports no shared lib, so no released version had that fault | CHANGELOG.md:76 | 1 | BLAKE |
| R7 | [1/3] | ⚪ | The new sentence "The script reads only paths that start with scripts/, ... or a placeholder" is false for the non-executable check, which also matches `./scripts/...`, absolute and `~/...` command words (check_authoring.py:204-208 and :234); the wording is the one the PRD dictates | skills/audit-authoring/SKILL.md:70 | 6 | BLAKE |

## Alice

Two findings: R1, R2.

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

Five findings: R1, R3, R6, R7, and one that the script folded into R3:

- (low, CHANGELOG.md:78) "is now an error" for `name:x` and for stray text starting with `.` or `<` presents a change that is none: v0.2.2 (PyYAML) already failed on both with an error; the wording is the one the PRD dictates, so the gap is in the PRD.

B1: fail. All other B rules: pass.

The orchestrator read `validate_skill.py` at tag `v0.2.2`: it parses with `yaml.safe_load` and imports no shared `lib/`. That supports R3 and R6.

## Bob

Four findings: R1, R2, R4, R5 (R5 in his KNOWN bucket).

R1: fail
R2: fail
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: fail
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

- Tautological shapes: none in 101 test functions.
- Fail-first replay: 3 touched tests ran, 2 failed against the base, 1 passed (see R5).

The gate command prints no `PASS/FAIL/SKIP/EXIT` line, so `review-stage` and `verify` recorded no counts. The counts below come from the pytest summary in this cycle's gate log (`dev/bin/release-checks`, exit 0).

Verdict: 7 findings
Tests: 3332 passed (suite run this cycle)
