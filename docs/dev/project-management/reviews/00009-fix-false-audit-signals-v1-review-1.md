---
prd: docs/dev/project-management/prds/wip/00009-fix-false-audit-signals-v1.md
review: 1
date: 2026-12-25
head_sha: 019ff8476a6fd90eabfc1010b33669620757881c
codex_thread_id: 01a2aefa-1d2f-7252-affd-d73519ee6de0
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 170f7916
  carl: 6ea86ced
---

# Review: 00009-fix-false-audit-signals-v1

Diff range: `ccae88e2c75b86a91b62d8d0b04c01be2a50e58a..019ff8476a6fd90eabfc1010b33669620757881c`

codex_rung_guard: not fired

## Review Summary

Full review of tasks 1 to 3. No critical and no high finding.

- Alice, Blake and Bob (codex, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **Consolidation was corrected model-side.** The script left three shared findings in separate rows (move command built twice, age threshold lookup, archive destination in SKILL.md). They are merged below: 22 script rows became 19.
- Bob's two VERIFY items name no single command, so they were not queued. They were run in this cycle with `docs/dev/tmp/verify_00009_c1.py`:
  - Move collision: plain `mv` replaces an empty same-named destination dir (exit 0, content moved) and refuses a non-empty one (exit 1, source kept). `mv -n` does not move in either case and exits 0. Nothing is lost.
  - Malformed index: an undecodable index and `"entries": 1` crash both `check_projects` and `check_memory`. `check_projects` read the same index before this PRD, so the crash is older.
- The same script reproduced the trailing-ellipsis finding: `~/gone/...` is reported as missing `~/gone/`.
- The three fail-first replay lines are absorbed in the rows that name the same tests (finder `mech-check`).

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/3] | 🟡 | SKILL.md Step 4 still says to offer `projects-archive/` in the config dir or the trash root, but the new `fix` prefers the `projects-archive/` beside a symlinked projects target (skills/audit-filesystem/scripts/checks_projects.py:34); in that setup, the one the PRD cites, a model following Step 4 can pick another destination than the fix, so add a sentence that the destination comes from the finding's `fix` and keep the sentence pinned by lib/tests/test_cleanup_contract.py | skills/audit-filesystem/SKILL.md:66 | 3 | ALICE, BLAKE, BOB |
| R2 | [2/3] | 🟡 | Trailing ASCII ellipsis is stripped before the template check (skills/audit-filesystem/scripts/checks_memory.py:70), so an elided path such as `~/Library/zz-nope-...` is reported LOW as missing `~/Library/zz-nope-` while the same text ending in `…` is skipped (reproduced with `_missing_paths`); check `...` on the raw `match.group()` before the rstrip and add a trailing-ellipsis case to the skipped-lines test | skills/audit-filesystem/scripts/checks_memory.py:70 | 2 | ALICE, BOB |
| R3 | [2/3] | 🟡 | The `mv` command string is built twice (lines 37 and 42); set `dest = archive or config / "_checkup_trash" / today / "projects"`, build `move` once, and prefix `mkdir -p {quote(str(dest))} && ` only when `archive` is None | skills/audit-filesystem/scripts/checks_projects.py:36 | 3 | ALICE, BOB |
| R4 | [2/3] | 🟡 | The age threshold lookup repeats inside a nested f-string. Bind the threshold once inside the active project/user branch and reuse it for comparison and reporting. | skills/audit-filesystem/scripts/checks_memory.py:146 | 2 | ALICE, BOB |
| R5 | [1/3] | 🟡 | Existing files are reported as missing: the path token stops at `(` `)` `,` `;` or an apostrophe, so existing `report(1).txt` and `a,b.txt` give LOW "missing path .../report" and ".../a" (reproduced with mocked stat/listdir). The sibling fallback only covers names cut at a space | skills/audit-filesystem/scripts/checks_memory.py:27 | 2 | BLAKE |
| R6 | [1/3] | 🟡 | Missing cited paths are silently skipped when written as `**~/x**`, `_~/x_`, `<~/x>`, `{~/x}`, `file:~/x`, or followed by `?` (all reproduced, no finding). SKILL.md Step 3 now has the model review only flagged paths, so nothing else catches these | skills/audit-filesystem/scripts/checks_memory.py:27 | 2 | BLAKE |
| R7 | [1/3] | 🟡 | Spec requires the citing line quoted verbatim in each contradiction finding, but a second or later missing path on a line gets only "cited on the same line as X". Findings sort by title, so it can appear before or apart from the one holding the quote, and a test pins this behaviour (skills/audit-filesystem/scripts/test_memory_paths.py:94) | skills/audit-filesystem/scripts/checks_memory.py:154 | 2 | BLAKE |
| R8 | [1/3] | 🟡 | Archive discovery can raise PermissionError on Python 3.9 when an archive symlink points inside an inaccessible directory. Handle the failed probe explicitly and test that the audit continues without recommending an unverified destination. | skills/audit-filesystem/scripts/checks_projects.py:35 | 3 | BOB |
| R9 | [1/3] | 🟡 | The symlink test accepts either the original or resolved source path, although the contract requires the original. Replace the either-or assertion with `assert source == str(pdir)`. | skills/audit-filesystem/scripts/test_orphan_projects.py:153 | 3 | BOB |
| R10 | [1/3] | 🟡 | No test covers multiple candidates in one whitespace-delimited chunk. Add `[~/gone/a.md](~/gone/b.md)` and assert both findings and their citation text. | skills/audit-filesystem/scripts/test_memory_paths.py:94 | 2 | BOB |
| R11 | [1/3] | 🟡 | The recorded assumptions identify a conflict between the prescribed plain `mv` and the cleanup convention requiring `mv -n`. Compare both generated commands with the PRD 00001 collision rule using an existing same-named empty destination directory. | docs/dev/project-management/meta/assumptions.md:24 | 3 | BOB |
| R12 | [1/3] | 🟡 | The new memory activity probe inherits the previously recorded malformed-index risk. Run `check_memory` with a valid memory and separately an undecodable index and an index containing `"entries": 1`. Check that both audits complete. | skills/audit-filesystem/scripts/checks_memory.py:134 | 2 | BOB |
| R13 | [1/3] | 🟡 | [MECH] Three touched tests pass against the base revision. They preserve index precedence, project isolation and top-level transcript selection. These behaviors predate the dormancy fix. | lib/tests/test_claude_paths.py:182 | 1 | BOB, mech-check |
| R14 | [1/3] | 🟡 | [MECH] Nine touched cases pass against the base revision. They preserve existing dormancy, unresolved-source and age-window behavior outside the changed verdicts. | skills/audit-filesystem/scripts/test_filesystem.py:93 | general | BOB, mech-check |
| R15 | [1/3] | 🟡 | [MECH] Four touched cases pass against the base revision. Empty-project handling and the audit's read-only behavior predate the fix-text change. | skills/audit-filesystem/scripts/test_orphan_projects.py:173 | 3 | BOB, mech-check |
| R16 | [1/3] | ⚪ | The loop variable `age` shadows the parametrized `age` argument of the same test; rename it to `transcript_age` | skills/audit-filesystem/scripts/test_memory_paths.py:70 | 2 | ALICE |
| R17 | [1/3] | ⚪ | Carve-outs the spec does not list: absolute paths under /tmp, /private/tmp and /var/folders (outside the config dir), single-segment absolute paths, and paths whose first directory does not exist are never checked. A removed scratch or spike dir in temp is therefore never flagged, and SKILL.md does not mention these limits | skills/audit-filesystem/scripts/checks_memory.py:76 | 2 | BLAKE |
| R18 | [1/3] | ⚪ | Memory files are stat'ed and read with no error guard: a dangling `*.md` symlink, an unreadable file, or a directory named `*.md` crashes the whole filesystem audit instead of being reported (conventions.md "Skipped-input contract"). This looks older than this change (read from the code, not reproduced) | skills/audit-filesystem/scripts/checks_memory.py:138 | 2 | BLAKE |
| R19 | [1/3] | ⚪ | A directory named `*.jsonl` contributes its mtime as activity. The reviewed design explicitly includes every matching entry and records this limitation, so changing the selection rule exceeds the approved contract. | lib/claude_paths.py:156 | 1 | BOB |

## Alice

[ALICE] 🟡 Trailing ASCII ellipsis is stripped before the template check (skills/audit-filesystem/scripts/checks_memory.py:70), so an elided path such as `~/Library/zz-nope-...` is reported LOW as missing `~/Library/zz-nope-` while the same text ending in `…` is skipped (reproduced with `_missing_paths`); check `...` on the raw `match.group()` before the rstrip and add a trailing-ellipsis case to the skipped-lines test | File: skills/audit-filesystem/scripts/checks_memory.py:70 | Task: 2
[ALICE] 🟡 SKILL.md Step 4 still says to offer `projects-archive/` in the config dir or the trash root, but the new `fix` prefers the `projects-archive/` beside a symlinked projects target (skills/audit-filesystem/scripts/checks_projects.py:34); in that setup, the one the PRD cites, a model following Step 4 can pick another destination than the fix, so add a sentence that the destination comes from the finding's `fix` and keep the sentence pinned by lib/tests/test_cleanup_contract.py | File: skills/audit-filesystem/SKILL.md:66 | Task: 3
[ALICE] 🟡 The `mv` command string is built twice (lines 37 and 42); set `dest = archive or config / "_checkup_trash" / today / "projects"`, build `move` once, and prefix `mkdir -p {quote(str(dest))} && ` only when `archive` is None | File: skills/audit-filesystem/scripts/checks_projects.py:36 | Task: 3
[ALICE] ⚪ `STALENESS_DAYS[f"memory_{mtype}"]` is built twice across an over-long line; bind `limit = STALENESS_DAYS.get(f"memory_{mtype}")` and test `active and limit and age > limit`, which also removes the `mtype in (...)` tuple | File: skills/audit-filesystem/scripts/checks_memory.py:146 | Task: 2
[ALICE] ⚪ The loop variable `age` shadows the parametrized `age` argument of the same test; rename it to `transcript_age` | File: skills/audit-filesystem/scripts/test_memory_paths.py:70 | Task: 2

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

[BLAKE] 🟡 Existing files are reported as missing: the path token stops at `(` `)` `,` `;` or an apostrophe, so existing `report(1).txt` and `a,b.txt` give LOW "missing path .../report" and ".../a" (reproduced with mocked stat/listdir). The sibling fallback only covers names cut at a space | File: skills/audit-filesystem/scripts/checks_memory.py:27 | Task: 2
[BLAKE] 🟡 Missing cited paths are silently skipped when written as `**~/x**`, `_~/x_`, `<~/x>`, `{~/x}`, `file:~/x`, or followed by `?` (all reproduced, no finding). SKILL.md Step 3 now has the model review only flagged paths, so nothing else catches these | File: skills/audit-filesystem/scripts/checks_memory.py:27 | Task: 2
[BLAKE] 🟡 Spec requires the citing line quoted verbatim in each contradiction finding, but a second or later missing path on a line gets only "cited on the same line as X". Findings sort by title, so it can appear before or apart from the one holding the quote, and a test pins this behaviour (skills/audit-filesystem/scripts/test_memory_paths.py:94) | File: skills/audit-filesystem/scripts/checks_memory.py:154 | Task: 2
[BLAKE] ⚪ Carve-outs the spec does not list: absolute paths under /tmp, /private/tmp and /var/folders (outside the config dir), single-segment absolute paths, and paths whose first directory does not exist are never checked. A removed scratch or spike dir in temp is therefore never flagged, and SKILL.md does not mention these limits | File: skills/audit-filesystem/scripts/checks_memory.py:76 | Task: 2
[BLAKE] ⚪ The archive lookup prefers `<resolved projects dir>/../projects-archive` over the spec's `<config dir>/projects-archive/`, even when both exist. SKILL.md:67 still tells the operator "`projects-archive/` in the config dir", so the script's fix and the skill prose can name different destinations for a symlinked `projects` | File: skills/audit-filesystem/scripts/checks_projects.py:34 | Task: 3
[BLAKE] ⚪ Memory files are stat'ed and read with no error guard: a dangling `*.md` symlink, an unreadable file, or a directory named `*.md` crashes the whole filesystem audit instead of being reported (conventions.md "Skipped-input contract"). This looks older than this change (read from the code, not reproduced) | File: skills/audit-filesystem/scripts/checks_memory.py:138 | Task: 2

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
B14: fail
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

FIX:
- [BOB] 🟡 Trailing punctuation stripping turns the template `~/gone/...` into `~/gone/` and produces a false LOW. Reject terminal ellipses before stripping periods and add a regression test. | File: skills/audit-filesystem/scripts/checks_memory.py:70 | Task: 2
- [BOB] 🟡 Archive discovery can raise PermissionError on Python 3.9 when an archive symlink points inside an inaccessible directory. Handle the failed probe explicitly and test that the audit continues without recommending an unverified destination. | File: skills/audit-filesystem/scripts/checks_projects.py:35 | Task: 3
- [BOB] 🟡 Step 4 directs remediation to the config directory or trash even when the real projects directory has a sibling archive. State the same destination precedence as the generated fix. | File: skills/audit-filesystem/SKILL.md:66 | Task: 3
- [BOB] 🟡 The symlink test accepts either the original or resolved source path, although the contract requires the original. Replace the either-or assertion with `assert source == str(pdir)`. | File: skills/audit-filesystem/scripts/test_orphan_projects.py:153 | Task: 3
- [BOB] 🟡 No test covers multiple candidates in one whitespace-delimited chunk. Add `[~/gone/a.md](~/gone/b.md)` and assert both findings and their citation text. | File: skills/audit-filesystem/scripts/test_memory_paths.py:94 | Task: 2
- [BOB] 🟡 Both destination branches construct the same quoted move command. Select the destination and optional directory-creation prefix first, then construct the move once. | File: skills/audit-filesystem/scripts/checks_projects.py:36 | Task: 3
- [BOB] 🟡 The age threshold lookup repeats inside a nested f-string. Bind the threshold once inside the active project/user branch and reuse it for comparison and reporting. | File: skills/audit-filesystem/scripts/checks_memory.py:146 | Task: 2

VERIFY:
- [BOB] 🟡 The recorded assumptions identify a conflict between the prescribed plain `mv` and the cleanup convention requiring `mv -n`. Compare both generated commands with the PRD 00001 collision rule using an existing same-named empty destination directory. | File: docs/dev/project-management/meta/assumptions.md:24 | Task: 3
- [BOB] 🟡 The new memory activity probe inherits the previously recorded malformed-index risk. Run `check_memory` with a valid memory and separately an undecodable index and an index containing `"entries": 1`. Check that both audits complete. | File: skills/audit-filesystem/scripts/checks_memory.py:134 | Task: 2

KNOWN:
- [BOB] 🟡 [MECH] Three touched tests pass against the base revision. They preserve index precedence, project isolation and top-level transcript selection. These behaviors predate the dormancy fix. | File: lib/tests/test_claude_paths.py:182 | Task: 1
- [BOB] 🟡 [MECH] Nine touched cases pass against the base revision. They preserve existing dormancy, unresolved-source and age-window behavior outside the changed verdicts. | File: skills/audit-filesystem/scripts/test_filesystem.py:93 | Task: general
- [BOB] 🟡 [MECH] Four touched cases pass against the base revision. Empty-project handling and the audit's read-only behavior predate the fix-text change. | File: skills/audit-filesystem/scripts/test_orphan_projects.py:173 | Task: 3
- [BOB] ⚪ A directory named `*.jsonl` contributes its mtime as activity. The reviewed design explicitly includes every matching entry and records this limitation, so changing the selection rule exceeds the approved contract. | File: lib/claude_paths.py:156 | Task: 1

R1: fail
R2: fail
R3: pass
R4: fail
R6: pass
R7: pass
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

## Verification-check queue

No queue file. Both VERIFY items were run in this cycle.

Verdict: 19 findings
Tests: 1641 passed, 0 failed, 0 skipped (reused from last-verification.json at 405f045)
