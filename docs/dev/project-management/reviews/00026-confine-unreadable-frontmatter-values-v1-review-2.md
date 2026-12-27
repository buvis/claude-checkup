---
prd: docs/dev/project-management/prds/wip/00026-confine-unreadable-frontmatter-values-v1.md
review: 2
date: 2026-12-26
head_sha: 04ba349b0984a6b4071a31c25a92e92f2a826896
codex_thread_id: 01a2b09d-4c30-7f30-b060-540b22a6b9f8
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 57b20c5c
  carl: b1741669
---

# Review: 00026-confine-unreadable-frontmatter-values-v1

Diff range: `06c34e2f6b58c2d558b0e297460ab2986ae8ccfb..04ba349b0984a6b4071a31c25a92e92f2a826896`

codex_rung_guard: not fired

## Review Summary

Incremental review of the cycle 1 rework (tasks 6, 7 and 8). No critical finding. Three high findings are open (R1, R2 and R4).

- Alice, Blake and Bob (codex, inlined prompt, prior thread passed for resume) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- The coordinator ran the cycle 1 reproduction again: every cycle 1 high example now gives the expected result.
- The coordinator reproduced R1 to R4 with `docs/dev/tmp/repro_00026_c2.py` at the base `136aa035`, at the pre-rework commit `06c34e2f` and at HEAD.
- **R1 is new in the rework.** A link into an unreadable `references/sub/` ends in exit 0 and `[OK] Skill is valid!`. Before the rework it was a traceback on Python 3.9 and a false broken reference on 3.15, both with exit 1.
- R2, R3 and R4 give the same `DOCUMENT` result at all three revisions, so the rework left them open and did not cause them.
- **Consolidation was corrected model-side.** The script joined three defects at `lib/frontmatter.py` into one row (tab-indented lines, a nested flow closer, quoted items at column 0); they are R3, R4 and R6 here. It kept two pairs apart that state one defect; they are R1 and R2. It also auto-dismissed Blake's tab finding against the settled "dash with a tab" entry, which is a different defect; it is R3 here.
- R1 and R2 carry the highest severity that a reviewer gave. Alice and Blake rate R1 low, and Alice rates R2 medium.
- Fail-first replay: 168 touched tests ran, 39 fail at the pre-rework commit, 129 pass.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/3] | 🟠 | F4 `_check_references` silently ignores every `OSError` outside `MISSING_ERRNOS`. A listable `references/` containing an inaccessible subdirectory can now produce an unconditional success despite an unchecked link. The resource-directory check cannot detect that failure. | skills/audit-authoring/scripts/validate_skill.py:240 | 7 | ALICE, BLAKE, BOB |
| R2 | [2/3] | 🟠 | F2 Prior R4 remains incomplete. Plain lines such as `-1`, `--flag`, `?query` and `:text` return `DOCUMENT` between keys. The first character alone does not determine whether it is a YAML indicator. | lib/frontmatter.py:215 | 6 | ALICE, BOB |
| R3 | [2/3] | 🟡 | A tab-indented line (tab-indented nested map, wrapped value, list item or block-scalar line) returns `({}, [DOCUMENT])`, so every field check is skipped and a bad `context` in the same file passes with exit 0. Reproduced with `name: x` / `metadata:` / `<TAB>author: y` / `context: thread`. Such a line cannot be a top-level key, and PyYAML rejects these blocks. This breaks "DOCUMENT is returned only when the block cannot be delimited or a top-level key cannot be read" and "A tab no longer discards the block". The tab-indented-key case is pinned at lib/tests/test_frontmatter_confinement.py:231 | lib/frontmatter.py:215 | 3 | ALICE, BLAKE |
| R4 | [1/3] | 🟠 | F1 Prior R2 remains incomplete. `allowed-tools: [\n  [Read\n]\n  ]\ncontext: thread` returns `DOCUMENT`. `_skip_closers` scans past the indented outer closer but returns its index, hiding the context error. | lib/frontmatter.py:116 | 6 | BOB |
| R5 | [1/3] | 🟡 | The new error classification in `_check_references` is only tested for ENOENT and EACCES. No test reaches the `ValueError` branch (`[n](a<NUL>b)`) or the ENOTDIR, ELOOP and ENAMETOOLONG entries of `MISSING_ERRNOS`, so removing any of them leaves the tests green. Add a parametrized case with a NUL link, a 400-character name, `SKILL.md/x` and a symlink loop | skills/audit-authoring/scripts/validate_skill.py:242 | 7 | ALICE |
| R6 | [1/3] | 🟡 | A column-0 line that cannot be a key (starts with a quote or bracket, has no colon) returns DOCUMENT because of a value. `allowed-tools: [` / `"Read",` / `"Bash"` / `]` / `context: thread` gives `({}, [''])`, so the context error is hidden and the exit code is 0, although PyYAML reads the block. `allowed-tools:` / `[Read, Bash]` does the same. The spec keeps DOCUMENT only for lines that may still be a YAML key. The behavior is pinned at lib/tests/test_frontmatter_confinement.py:278 | lib/frontmatter.py:215 | 2 | BLAKE |
| R7 | [1/3] | 🟡 | F3 Prior R3 misses a tab-only line after a column-zero comment following a block scalar. `description: \|\n  text\n# note\n\t\ncontext: thread` leaves `description` readable because the scalar stops at the comment and the outer loop skips the tab. | lib/frontmatter.py:147 | 6 | BOB |
| R8 | [1/3] | 🟡 | F5 The new unreadable-reference regression test skips under root and assumes the operating system returns an English permission message. This leaves the regression untested under privileged CI and makes the assertion locale-dependent. | skills/audit-authoring/scripts/test_validate_skill.py:432 | 7 | BOB |
| R9 | [1/3] | 🟡 | F6 The documented behavior that a key made complex solely by a tab consumes a following closer lacks a regression test. | lib/tests/test_frontmatter_confinement.py:181 | 6 | BOB |
| R10 | [1/3] | 🟡 | F7 `typed_fields` checks `_Unread.KEY` twice around the mapping-error branch. Both operations belong to the same verdict. | lib/frontmatter.py:97 | 6 | BOB |
| R11 | [1/3] | 🟡 | F8 `fail_listing` now intercepts `Path.iterdir` directly, making the additional `os.listdir` and `os.scandir` patches redundant for the production listing path. | skills/audit-authoring/scripts/test_validate_skill.py:405 | 7 | BOB |
| R12 | [1/3] | 🟡 | F9 The new tab-indented-key test repeats the exact verdict already covered by the strengthened test at line 132. Both exercise a readable key followed by a tab-indented key and another readable key. | lib/tests/test_frontmatter_confinement.py:231 | 8 | BOB |
| R13 | [1/3] | 🟡 | 30 touched test(s) pass against the pre-change code: test_typed_reads_a_tab_in_a_one_line_quoted_value_as_content +24 more | lib/tests/test_frontmatter.py | general | mech-check |
| R14 | [1/3] | 🟡 | 61 touched test(s) pass against the pre-change code: test_typed_consumes_the_body_of_an_unreadable_block_marker, test_typed_reads_block_scalars_before_another_key +55 more | lib/tests/test_frontmatter_block_scalars.py | general | mech-check |
| R15 | [1/3] | 🟡 | 38 touched test(s) pass against the pre-change code: test_typed_reports_a_line_that_starts_with_a_tab_and_reads_no_key_from_it, test_typed_rejects_the_document_for_a_column_zero_closer_outside_the_rule +32 more | lib/tests/test_frontmatter_confinement.py | general | mech-check |
| R16 | [1/3] | ⚪ | The spec asks for the CHANGELOG entry in the same commit as each fix. Fix commits 2004096 and d736403 change lib/frontmatter.py without touching CHANGELOG.md. The existing unreleased entry does cover the behavior | CHANGELOG.md:70 | 1 | BLAKE |

## Alice

[ALICE] 🟡 `_is_stray` treats `-`, `?` and `:` as indicators even when a non-space follows, but YAML reads such a line as plain text. `name: a` / `--dry-run skips writes` / `context: thread` gives `({}, [DOCUMENT])`, not `(None, [])`, so the validator hides the context error on a block PyYAML rejects (also `-5 items`, `:note`, `?maybe`). This is a narrower remainder of the cycle 1 plain-text finding. Treat these three as indicators only before a space, tab or end of line, and add one case | File: lib/frontmatter.py:215 | Task: 6
[ALICE] 🟡 The new error classification in `_check_references` is only tested for ENOENT and EACCES. No test reaches the `ValueError` branch (`[n](a<NUL>b)`) or the ENOTDIR, ELOOP and ENAMETOOLONG entries of `MISSING_ERRNOS`, so removing any of them leaves the tests green. Add a parametrized case with a NUL link, a 400-character name, `SKILL.md/x` and a symlink loop | File: skills/audit-authoring/scripts/validate_skill.py:242 | Task: 7
[ALICE] ⚪ A link that cannot be checked is dropped with no warning when the listing check does not catch it. With `references/sub/` at mode 000, or `references/` at mode 600, a link to a missing file returns `([], [])` (reproduced on Python 3.9). Append a "could not be checked" warning when the resource directory warning does not already cover it | File: skills/audit-authoring/scripts/validate_skill.py:240 | Task: 7
[ALICE] ⚪ A content line that starts with a tab under a key (`tags:` / `<tab>- a`, or `<tab>more` inside a `>` block) still returns `({}, [DOCUMENT])` and hides the other field errors, although the PRD says a tab lists only its key. The cycle 1 decision to keep `DOCUMENT` named only a tab-indented key line | File: lib/frontmatter.py:91 | Task: 6
R1: fail
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: fail
R10: fail
R11: pass
R12: pass
R13: pass

## Blake

[BLAKE] 🟡 A tab-indented line (tab-indented nested map, wrapped value, list item or block-scalar line) returns `({}, [DOCUMENT])`, so every field check is skipped and a bad `context` in the same file passes with exit 0. Reproduced with `name: x` / `metadata:` / `<TAB>author: y` / `context: thread`. Such a line cannot be a top-level key, and PyYAML rejects these blocks. This breaks "DOCUMENT is returned only when the block cannot be delimited or a top-level key cannot be read" and "A tab no longer discards the block". The tab-indented-key case is pinned at lib/tests/test_frontmatter_confinement.py:231 | File: lib/frontmatter.py:215 | Task: 3
[BLAKE] 🟡 A column-0 line that cannot be a key (starts with a quote or bracket, has no colon) returns DOCUMENT because of a value. `allowed-tools: [` / `"Read",` / `"Bash"` / `]` / `context: thread` gives `({}, [''])`, so the context error is hidden and the exit code is 0, although PyYAML reads the block. `allowed-tools:` / `[Read, Bash]` does the same. The spec keeps DOCUMENT only for lines that may still be a YAML key. The behavior is pinned at lib/tests/test_frontmatter_confinement.py:278 | File: lib/frontmatter.py:215 | Task: 2
[BLAKE] ⚪ A link into an unreadable directory other than `scripts/`, `references/` or `assets/` is now dropped with no error and no warning, because any errno outside `MISSING_ERRNOS` is ignored. From the code, the validator can then print "[OK] Skill is valid!" for a target it never checked (not run) | File: skills/audit-authoring/scripts/validate_skill.py:242 | Task: 5
[BLAKE] ⚪ The spec asks for the CHANGELOG entry in the same commit as each fix. Fix commits 2004096 and d736403 change lib/frontmatter.py without touching CHANGELOG.md. The existing unreleased entry does cover the behavior | File: CHANGELOG.md:70 | Task: 1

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
B14: pass
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

[BOB] 🟠 F1 Prior R2 remains incomplete. `allowed-tools: [\n  [Read\n]\n  ]\ncontext: thread` returns `DOCUMENT`. `_skip_closers` scans past the indented outer closer but returns its index, hiding the context error. | File: lib/frontmatter.py:116 | Task: 6
[BOB] 🟠 F2 Prior R4 remains incomplete. Plain lines such as `-1`, `--flag`, `?query` and `:text` return `DOCUMENT` between keys. The first character alone does not determine whether it is a YAML indicator. | File: lib/frontmatter.py:215 | Task: 6
[BOB] 🟡 F3 Prior R3 misses a tab-only line after a column-zero comment following a block scalar. `description: \|\n  text\n# note\n\t\ncontext: thread` leaves `description` readable because the scalar stops at the comment and the outer loop skips the tab. | File: lib/frontmatter.py:147 | Task: 6
[BOB] 🟠 F4 `_check_references` silently ignores every `OSError` outside `MISSING_ERRNOS`. A listable `references/` containing an inaccessible subdirectory can now produce an unconditional success despite an unchecked link. The resource-directory check cannot detect that failure. | File: skills/audit-authoring/scripts/validate_skill.py:240 | Task: 7
[BOB] 🟡 F5 The new unreadable-reference regression test skips under root and assumes the operating system returns an English permission message. This leaves the regression untested under privileged CI and makes the assertion locale-dependent. | File: skills/audit-authoring/scripts/test_validate_skill.py:432 | Task: 7
[BOB] 🟡 F6 The documented behavior that a key made complex solely by a tab consumes a following closer lacks a regression test. | File: lib/tests/test_frontmatter_confinement.py:181 | Task: 6
[BOB] 🟡 F7 `typed_fields` checks `_Unread.KEY` twice around the mapping-error branch. Both operations belong to the same verdict. | File: lib/frontmatter.py:97 | Task: 6
[BOB] 🟡 F8 `fail_listing` now intercepts `Path.iterdir` directly, making the additional `os.listdir` and `os.scandir` patches redundant for the production listing path. | File: skills/audit-authoring/scripts/test_validate_skill.py:405 | Task: 7
[BOB] 🟡 F9 The new tab-indented-key test repeats the exact verdict already covered by the strengthened test at line 132. Both exercise a readable key followed by a tab-indented key and another readable key. | File: lib/tests/test_frontmatter_confinement.py:231 | Task: 8

FIX:
- F1 — lib/frontmatter.py:116 — Consume indented continuation lines after a matched closer through the next column-zero content line. Add a nested-flow regression with an indented final closer.
- F2 — lib/frontmatter.py:215 — Recognize contextual `-`, `?` and `:` indicators by their following character. Test plain prefixes alongside explicit keys and sequence indicators.
- F3 — lib/frontmatter.py:147 — Include intervening blank and comment lines in the tab ownership check without changing scalar text or chomping. Add the comment-separated tab case.
- F4 — skills/audit-authoring/scripts/validate_skill.py:240 — Warn when a reference cannot be checked. Suppress duplicate warnings when the resource-directory check already reports the same failure. Test an inaccessible nested target under a readable resource directory.
- F5 — skills/audit-authoring/scripts/test_validate_skill.py:432 — Mock `Path.stat` for the linked target and use `fail_listing` for its parent. Supply deterministic permission exceptions and remove the conditional skip.
- F6 — lib/tests/test_frontmatter_confinement.py:181 — Add `first: a\tb`, `]`, `context: thread` and assert that only `first` is complex.
- F7 — lib/frontmatter.py:97 — Handle `NOT_A_MAPPING` first, then combine closer consumption and complex-key registration in one branch.
- F8 — skills/audit-authoring/scripts/test_validate_skill.py:405 — Retain the `Path.iterdir` patch and remove the redundant operating-system patches from this helper.
- F9 — lib/tests/test_frontmatter_confinement.py:231 — Keep the strengthened parameterized coverage at line 132 and remove the duplicate test.

VERIFY:
- (none)

KNOWN:
- (none)

R1: fail
R2: fail
R3: fail
R4: pass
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

No queue file. No lens named a runnable check.

Verdict: 16 findings
Tests: 2826 passed, 0 failed, 0 skipped (reused from last-verification.json at 9ce0921)
