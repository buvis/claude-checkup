---
prd: docs/dev/project-management/prds/wip/00021-exclude-dev-files-from-plugin-payload-v1.md
review: 2
date: 2026-12-27
head_sha: f15e88c849588f1dc524fa6c03d91bf2c9f74d78
codex_thread_id: 01a2b7dd-2110-7310-a66c-32bf41b33220
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: b4fa3096
  carl: 042e3f04
---

# Review: 00021-exclude-dev-files-from-plugin-payload-v1

Diff range: `cd7aaaf871b275ebeaade00d37e1afe23c70bc35..f15e88c849588f1dc524fa6c03d91bf2c9f74d78`

codex_rung_guard: not fired

## Review Summary

Incremental review of the cycle 1 rework. The cycle 1 high finding (test-only helper modules in the payload) is resolved: Alice and Bob confirm it, and a fresh build is identical to the committed `dist/claude-checkup/` (`diff -r`). One high finding is open (R1). It concerns the hand-off text, not the code.

- Alice, Blake and Bob (codex, inlined prompt, resumed thread) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **R1 is confirmed.** `claude-plugins/scripts/validate-versions.mjs` lines 56 and 59 reject the source object that hand-off step 3 prescribes. Blake cited the validator, which is in another repository. The File cell names the hand-off step in the PRD instead, because the defect of this PRD is there.
- **R2 is refuted.** The three PRDs are committed at HEAD under `prds/backlog/`. The deletions are uncommitted, and each PRD is in `prds/wip/` of its own worktree.
- **R4 is refuted.** The mechanical replay puts the renamed test files on the old code, so the old helpers have no importer there. The new test was run at c4d159e, the commit before the rename: it fails and names the old fixture modules. Alice got the same result.
- R2's issue text was shortened, because its command held pipe characters that break the table.
- Bob's VERIFY item: not queued (command shape: a pipe). The check was run by hand, see R2.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [1/3] | 🟠 | PRD hand-off steps 3-4 will fail the central repo's CI. `validate-versions.mjs` rejects any claude-checkup source other than `url` (line 56) and any `path` pin (line 59), and `.github/workflows/validate-versions.yml` runs it. The `git-subdir` object with `path: dist/claude-checkup` turns it red. The validator must accept `git-subdir` before that commit, or the hand-off must say so | docs/dev/project-management/prds/wip/00021-exclude-dev-files-from-plugin-payload-v1.md:118 | general | BLAKE |
| R2 | [1/3] | 🟠 | The diff deletes three unrelated backlog PRDs required by the active batch. List `docs/dev/project-management/prds/` at f15e88c with `git ls-tree` to confirm that 00029, 00031 and 00033 survive elsewhere. Restore any missing PRD from `cd7aaaf`. | docs/dev/project-management/prds/backlog/00029-fix-tombstone-candidates-in-nested-commands-v1.md:1 | general | BOB |
| R3 | [1/3] | 🟡 | The rework adds `is_test_side()` but the same test-file predicate (`conftest.py` or `test_*.py`) stays written inline twice in the same file, at lines 160-161 and 190-191. Use `not is_test_side(name)` in `tracked_sources` and `is_test_side(path)` in the banned-path check. Behavior is unchanged. | dev/tests/test_build_payload.py:242 | 2 | ALICE |
| R4 | [1/3] | 🟡 | The fixture rename resolves cycle 1 R1, but the new regression test passes against `cd7aaaf`. Updated test imports leave the old helpers without importers, so the comprehension excludes them. Assert directly that both original fixture paths are absent from the built payload. | dev/tests/test_build_payload.py:264 | 2 | BOB, mech-check |
| R5 | [1/3] | 🟡 | `repo_importers` parses every tracked and untracked Python file outside `dist/`. An unrelated unfinished Python file can break release checks. Limit the scan to tracked Python sources and tests relevant to the payload. | dev/tests/test_build_payload.py:227 | 2 | BOB |
| R6 | [1/3] | ⚪ | The builder skips more than the PRD lists (`.*`, `*.egg-info`, `htmlcov`, `*.pyo`/`*.pyd`). A hidden file that a skill later needs under `lib/`, `reference/` or `skills/` would be dropped with no message. No tracked file is affected today | dev/bin/build-payload:125 | general | BLAKE |
| R7 | [1/3] | ⚪ | `claude plugin validate` fails on the self-ref marketplace and on the built payload because the name `claude-checkup` is reserved. The name looks older than this work. No test or check of mine performed a real install, so the success metric "self-ref marketplace installs from the payload dir" is unverified | .claude-plugin/marketplace.json:9 | general | BLAKE |

### Auto-dismissed (ledger)

- Blake, low: the builder does not delete the out dir first in all cases (dev/bin/build-payload:102). Matched reason: single-voice.
- Blake, low: the payload carries the extra file `.build-payload` (dev/bin/build-payload:144). Matched reason: single-voice.

## Alice

[ALICE] 🟡 The rework adds `is_test_side()` but the same test-file predicate (`conftest.py` or `test_*.py`) stays written inline twice in the same file, at lines 160-161 and 190-191. Use `not is_test_side(name)` in `tracked_sources` and `is_test_side(path)` in the banned-path check. Behavior is unchanged. | File: dev/tests/test_build_payload.py:242 | Task: 2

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

Notes (not findings):
- Prior R1 (test helper modules in the payload) is resolved. Both helpers are now `test_*_fixtures.py`, all imports are updated, and `dist/claude-checkup/` tracks no test, conftest or fixtures file. `skills/` and `lib/` differ from `dist/` only by ignored caches.
- Prior R2-R4 are settled as discarded and I did not re-raise them.
- The `[MECH]` fail-first line is a replay artifact. I ran the new test at c4d159e (before the rename) in a temp clone and it failed, naming the two old fixture modules.
- `dev/tests`, `audit-frictions` and `audit-spend` at HEAD: 181 passed. I did not run the full suite.
- I did not do a fresh payload build: warden blocked the direct `build-payload` call, and I did not try another route.
- The diff shows backlog PRDs 00029, 00031 and 00033 as deleted. These deletions are uncommitted and are not from the rework commits. Three feature worktrees under `/Users/bob/git/src/worktrees/claude-checkup/` hold the files, so this looks like parallel lane work. Do not commit the deletions with this PRD's review state unless that is intended.
- No tracked file changed. My temp clone `/tmp/alice-c2-C4yQkh` is still there because warden blocked its removal.

## Blake

[BLAKE] 🟠 PRD hand-off steps 3-4 will fail the central repo's CI. `validate-versions.mjs` rejects any claude-checkup source other than `url` (line 56) and any `path` pin (line 59), and `.github/workflows/validate-versions.yml` runs it. The `git-subdir` object with `path: dist/claude-checkup` turns it red. The validator must accept `git-subdir` before that commit, or the hand-off must say so | File: ../claude-plugins/scripts/validate-versions.mjs:56 | Task: general
[BLAKE] ⚪ The builder does not "delete the out dir first" in all cases. A non-empty `--out` with no `.build-payload` marker, or holding a `.git` entry, exits 2 and keeps its stale files. The PRD error case (stale files gone after the build) holds only for a dir an earlier build made. This is a safety guard that the PRD does not state | File: dev/bin/build-payload:102 | Task: general
[BLAKE] ⚪ The payload carries an extra file, `.build-payload`, which is not in the PRD's output list. It is committed under `dist/claude-checkup/` and ships to users | File: dev/bin/build-payload:144 | Task: general
[BLAKE] ⚪ The builder skips more than the PRD lists (`.*`, `*.egg-info`, `htmlcov`, `*.pyo`/`*.pyd`). A hidden file that a skill later needs under `lib/`, `reference/` or `skills/` would be dropped with no message. No tracked file is affected today | File: dev/bin/build-payload:125 | Task: general
[BLAKE] ⚪ `claude plugin validate` fails on the self-ref marketplace and on the built payload because the name `claude-checkup` is reserved. The name looks older than this work. No test or check of mine performed a real install, so the success metric "self-ref marketplace installs from the payload dir" is unverified | File: .claude-plugin/marketplace.json:9 | Task: general

B1: pass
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
- [BOB] 🟡 The fixture rename resolves cycle 1 R1, but the new regression test passes against `cd7aaaf`. Updated test imports leave the old helpers without importers, so the comprehension excludes them. Assert directly that both original fixture paths are absent from the built payload. | File: dev/tests/test_build_payload.py:264 | Task: 2
- [BOB] 🟡 `repo_importers` parses every tracked and untracked Python file outside `dist/`. An unrelated unfinished Python file can break release checks. Limit the scan to tracked Python sources and tests relevant to the payload. | File: dev/tests/test_build_payload.py:227 | Task: 2

VERIFY:
- [BOB] 🟠 The diff deletes three unrelated backlog PRDs required by the active batch. Run `git ls-tree -r --name-only f15e88c -- docs/dev/project-management/prds/ | rg '/(00029|00031|00033)-'` to confirm all three survive elsewhere. Restore any missing PRD from `cd7aaaf`. | File: docs/dev/project-management/prds/backlog/00029-fix-tombstone-candidates-in-nested-commands-v1.md:1 | Task: general

KNOWN:
- (none)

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

No queue file. The only VERIFY item has a piped command.

Verdict: 7 findings
Tests: 2832 passed, 0 failed, 0 skipped (reused from last-verification.json at 307d86b)
