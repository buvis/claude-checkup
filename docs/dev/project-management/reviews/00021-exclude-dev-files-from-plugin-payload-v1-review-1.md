---
prd: docs/dev/project-management/prds/wip/00021-exclude-dev-files-from-plugin-payload-v1.md
review: 1
date: 2026-12-27
head_sha: cd7aaaf871b275ebeaade00d37e1afe23c70bc35
codex_thread_id: 01a2b7dd-2110-7310-a66c-32bf41b33220
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 69135c26
  carl: 58d94703
---

# Review: 00021-exclude-dev-files-from-plugin-payload-v1

Diff range: `b6515ff7df9ebf6ea8509852f81814afbad26b68..cd7aaaf871b275ebeaade00d37e1afe23c70bc35`

codex_rung_guard: not fired

## Review Summary

Full review of the merge that wires the payload into the release. No critical finding. One high finding is open (R1).

- Alice, Blake and Bob (codex, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- The builder and its tests were on master before the diff base. The prompts of Alice and Bob put them in scope, and Blake finds the code himself.
- A fresh `dev/bin/build-payload` output is identical to the committed `dist/claude-checkup/` (`diff -r`).
- **Consolidation was corrected model-side.** The script kept three wordings of the fixture-module defect as three rows, because the reviewers cite different files. They are R1 here, with the highest severity that a reviewer gave (Bob: high; Alice and Blake: medium).
- Mechanical test checks: no tautological shape. Fail-first replay: all 5 touched tests fail at the base.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/3] | 🟠 | The payload ships two test-only helper modules, `frictions_fixtures.py` (153 lines) and `spend_fixtures.py` (99 lines, skills/audit-spend/scripts/spend_fixtures.py:1). Only their `conftest.py` and `test_*.py` files import them. This misses the PRD success metric "a payload with no test, conftest, cache or dev file" and makes the CHANGELOG line "no longer carry tests and dev files" (CHANGELOG.md:31) only partly true. The builder follows the PRD's skip list, so the gap comes from the file names. Simplest fix: rename them to `test_frictions_fixtures.py` and `test_spend_fixtures.py`, which the builder and the completeness test already exclude, then update the imports and rebuild `dist/`. | skills/audit-frictions/scripts/frictions_fixtures.py:1 | general | ALICE, BLAKE, BOB |
| R2 | [1/3] | 🟡 | The committed payload test duplicates only part of the exclusion check at line 183. It accepts standalone `.pyc` files and files under `dev/`, `docs/` and `lib/tests/`. Extract the existing exclusion check and apply it to both payloads using relative paths. | dev/tests/test_build_payload.py:595 | 1 | BOB |
| R3 | [1/3] | ⚪ | "Delete the out dir first" is conditional. A non-empty `--out` dir without an exact `.build-payload` marker, or one holding a `.git` entry, exits 2 and keeps its stale files. Any dir the builder made is rebuilt as specified. The guard is protective, so record it in the PRD rather than remove it | dev/bin/build-payload:96 | 1 | BLAKE |
| R4 | [1/3] | ⚪ | Unspecified additions: a `.build-payload` marker is generated and shipped to users, extra skip patterns (`.*`, `*.pyo`/`*.pyd`, `*.egg-info`, `htmlcov`) are applied, and source symlink/missing checks abort the build. `.*` would silently drop any hidden file a skill needs later (none is tracked now) | dev/bin/build-payload:124 | 1 | BLAKE |

## Alice

[ALICE] 🟡 The payload ships two test-only helper modules, `frictions_fixtures.py` (153 lines) and `spend_fixtures.py` (99 lines, skills/audit-spend/scripts/spend_fixtures.py:1). Only their `conftest.py` and `test_*.py` files import them. This misses the PRD success metric "a payload with no test, conftest, cache or dev file" and makes the CHANGELOG line "no longer carry tests and dev files" (CHANGELOG.md:31) only partly true. The builder follows the PRD's skip list, so the gap comes from the file names. Simplest fix: rename them to `test_frictions_fixtures.py` and `test_spend_fixtures.py`, which the builder and the completeness test already exclude, then update the imports and rebuild `dist/`. | File: skills/audit-frictions/scripts/frictions_fixtures.py:1 | Task: general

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

Note (checks run): a fresh build into a temp dir was identical to the committed `dist/claude-checkup/` (`diff -rq`). `dev/tests` gave 59 passed. No tracked repo file was changed by this review. warden blocked the removal of my temp dir `/tmp/alice-payload-aICvu3`, so it is still there.

## Blake

[BLAKE] 🟡 Success metric "a payload with no test ... file" is not met. Two test-only helper modules ship: `spend_fixtures.py` (docstring "shared by the audit_spend tests") and `frictions_fixtures.py`, imported only by `conftest.py` and `test_*.py`. The builder follows the Behavior skip list, and Phase 0 acceptance requires every other `.py` to be present, so the PRD contradicts itself. Renaming both to a `test_*.py` name (and updating their imports) satisfies both without a PRD change | File: dist/claude-checkup/skills/audit-spend/scripts/spend_fixtures.py:1 | Task: 1
[BLAKE] ⚪ "Delete the out dir first" is conditional. A non-empty `--out` dir without an exact `.build-payload` marker, or one holding a `.git` entry, exits 2 and keeps its stale files. Any dir the builder made is rebuilt as specified. The guard is protective, so record it in the PRD rather than remove it | File: dev/bin/build-payload:96 | Task: 1
[BLAKE] ⚪ Unspecified additions: a `.build-payload` marker is generated and shipped to users, extra skip patterns (`.*`, `*.pyo`/`*.pyd`, `*.egg-info`, `htmlcov`) are applied, and source symlink/missing checks abort the build. `.*` would silently drop any hidden file a skill needs later (none is tracked now) | File: dev/bin/build-payload:124 | Task: 1

B1: fail
B2: pass
B3: pass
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

FIX:
- [BOB] 🟠 The payload ships two test-only modules, `frictions_fixtures.py` and `spend_fixtures.py`. Both build synthetic transcripts and use pytest fixtures. Rename the source helpers with a `test_` prefix, update their test imports and regenerate the payload. | File: dist/claude-checkup/skills/audit-frictions/scripts/frictions_fixtures.py:1, dist/claude-checkup/skills/audit-spend/scripts/spend_fixtures.py:1 | Task: general
- [BOB] 🟡 The committed payload test duplicates only part of the exclusion check at line 183. It accepts standalone `.pyc` files and files under `dev/`, `docs/` and `lib/tests/`. Extract the existing exclusion check and apply it to both payloads using relative paths. | File: dev/tests/test_build_payload.py:595 | Task: 1

VERIFY:
- (none)

KNOWN:
- (none)

R1: fail
R2: pass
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

## Verification-check queue

No queue file. The VERIFY bucket is empty.

Verdict: 4 findings
Tests: 2831 passed, 0 failed, 0 skipped (suite run this cycle)
