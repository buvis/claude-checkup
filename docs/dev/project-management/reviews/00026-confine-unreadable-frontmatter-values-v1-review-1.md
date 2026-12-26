---
prd: docs/dev/project-management/prds/wip/00026-confine-unreadable-frontmatter-values-v1.md
review: 1
date: 2026-12-26
head_sha: 06c34e2f6b58c2d558b0e297460ab2986ae8ccfb
codex_thread_id: 01a2b09d-4c30-7f30-b060-540b22a6b9f8
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 48aab258
  carl: 15494eb6
---

# Review: 00026-confine-unreadable-frontmatter-values-v1

Diff range: `136aa03519960371f506aad0fcca03d7f2642415..06c34e2f6b58c2d558b0e297460ab2986ae8ccfb`

codex_rung_guard: not fired

## Review Summary

Full review of tasks 1 to 5. No critical finding. Five high findings: four block shapes still discard the whole block, and an unreadable `references/` still breaks the validator when SKILL.md links into it.

- Alice, Blake and Bob (codex, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- The coordinator reproduced all five high findings with `docs/dev/tmp/repro_00026_c1.py`. The control block gave the correct verdict.
- **Consolidation was corrected model-side.** The script merged three different defects at `lib/frontmatter.py` into its R2; they are R2, R3 and R4 here. Four pairs that state the same defect were joined: plain text (R4), tab tests (R6), hedged test (R7) and test location (R8). 18 script rows became 16. Issue texts are edited to state the expected result.
- Bob's three VERIFY items name no runnable command, so no check was queued. They ask about replay cases, which are R12, R13 and R15.
- Fail-first replay: 433 touched tests ran, 161 fail at the base, 272 pass.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟠 | An unreadable `references/` (mode 000) with a SKILL.md link into it still breaks the validator. Python 3.9 ends in a PermissionError traceback from `full_path.exists()`, before the resource directory warning prints. Python 3.15 reports a false "Broken reference ... file not found" and exits 1. The PRD asks for one warning line, no traceback and an unchanged exit code. A target that cannot be checked is not a broken reference. The verdict must be the same on Python 3.9 and 3.15 (3.15 `exists()` hides the error, so use `stat()` and separate not-found from other OSError). Add a test with a link into the unreadable directory | skills/audit-authoring/scripts/validate_skill.py:236 | 5 | ALICE, BLAKE |
| R2 | [2/3] | 🟠 | A value whose closing line stands at column 0 still returns `({}, [DOCUMENT])`, which hides every other field error. Examples: `allowed-tools: [` / `  Read` / `]` / `context: thread`, a closing `}`, or a lone closing quote. Such a line cannot be a top-level key. When the key above is too complex, a column-0 line that holds only closing characters (with an optional comma or comment) must list that key, and reading must continue | lib/frontmatter.py:87 | 1 | ALICE, BLAKE |
| R3 | [2/3] | 🟠 | A line that holds only a tab, or a tab-indented comment, discards the whole block (`name: demo` / `<tab>` / `context: thread`), so the validator exits 0 with the context error hidden. The PRD says that a tab no longer discards the block and that a tab in a comment lists only its key. Such a line belongs to the key above and lists only that key; before the first key it is skipped. A tab-indented key line (`<tab>name: a`) keeps `DOCUMENT` | lib/frontmatter.py:82 | 3 | ALICE, BLAKE |
| R4 | [2/3] | 🟠 | `_is_stray` uses the restricted prefix grammar of scalar values, so plain text that starts with other characters gives `({}, [DOCUMENT])` and not `(None, [])`. Examples between keys: `./guide:en`, `.env files`, `+1 agreed`, `<tag> text`, a line that starts with a bullet character or a long dash. The PRD says that plain text with no colon-space and no final colon is stray. Separate the plain-line test from the value test: a line is plain unless it starts with a YAML indicator. Keep `DOCUMENT` for quoted, explicit and flow keys and for a space before the colon | lib/frontmatter.py:194 | 2 | BLAKE, BOB |
| R5 | [1/3] | 🟠 | `_has_value_sign` strips a comment only after a space. `name:x<tab># note: y` returns `DOCUMENT` because of the colon-space in the comment, while the same line with a space gives `(None, [])`. Accept a tab before the hash and add the case | lib/frontmatter.py:186 | 2 | BOB |
| R6 | [2/3] | 🟡 | The new tab handling in `_has_value_sign`, `_ONLY_PROPERTIES` and `_INDENTED_OR_ITEM` has no test: with all three reverted, the suites still pass. Add `name :<tab>x` (stays `DOCUMENT`), `tags: &x<tab># note` followed by `- item`, and `tags:` followed by `-<tab>item`, each with a readable key after it | lib/frontmatter.py:187 | 3 | ALICE, BOB |
| R7 | [2/3] | 🟡 | `test_typed_reports_a_line_that_starts_with_a_tab_and_reads_no_key_from_it` hedges with `or`, so either outcome satisfies it. Assert the exact result `({}, [DOCUMENT])` | lib/tests/test_frontmatter_confinement.py:186 | 3 | ALICE, BOB, mech-check |
| R8 | [2/3] | 🟡 | The PRD puts the tab acceptance cases in `lib/tests/test_frontmatter.py`, and its Phase 0 command does not run `lib/tests/test_frontmatter_confinement.py`. Move the required tab cases (tab in a double-quoted and a single-quoted value; tab in a plain value, a comment and a block scalar) to the named file, and move supplementary cases out so that it stays below 800 lines (798 now). Delete no case | lib/tests/test_frontmatter_confinement.py:87 | 3 | BLAKE, BOB |
| R9 | [1/3] | 🟡 | `_is_stray` recognizes a dash with a space but misses a dash with a tab. A column-0 `-<tab>item` after a filled key discards the block | lib/frontmatter.py:192 | 3 | BOB |
| R10 | [1/3] | 🟡 | `PermissionError("denied")` has no `strerror`, so the warning prints `could not be read: None` and loses the reason | skills/audit-authoring/scripts/validate_skill.py:247 | 5 | BOB |
| R11 | [1/3] | 🟡 | `_KEY_AND_QUOTED` duplicates the scalar quote grammar, and `_has_unquoted_tab` joins and parses every value again, also values without a tab | lib/frontmatter.py:100 | 3 | BOB |
| R12 | [1/3] | 🟡 | 192 touched tests pass against the pre-change code, including the forbidden-character cases | lib/tests/test_frontmatter.py:210 | general | BOB, mech-check |
| R13 | [1/3] | 🟡 | 69 touched tests pass against the pre-change code, including the unreadable-key and colon-line cases | lib/tests/test_frontmatter_confinement.py:28 | general | BOB, mech-check |
| R14 | [1/3] | 🟡 | 6 timing cases pass against the pre-change code | lib/tests/test_frontmatter_limits.py:26 | general | BOB, mech-check |
| R15 | [1/3] | 🟡 | 3 CLI cases pass against the pre-change code | skills/audit-authoring/scripts/test_validate_skill.py:488 | general | BOB, mech-check |
| R16 | [1/3] | 🟡 | Both resource directory control tests pass against the pre-change code | skills/audit-authoring/scripts/test_validate_skill_resource_dirs.py:19 | general | BOB, mech-check |

## Alice

[ALICE] 🟠 An unreadable `references/` (chmod 000) with a SKILL.md link into it still breaks the validator. Python 3.9 ends in a PermissionError traceback from `full_path.exists()` before the resource-dir warning prints; 3.15 reports a false "Broken reference ... file not found" and exits 1. This misses the PRD success metric "one warning line, with no traceback" (both cases reproduced). Catch OSError around the reference stat and cover it with a test, since the current tests only fake listdir/scandir | File: skills/audit-authoring/scripts/validate_skill.py:236 | Task: 5
[ALICE] 🟡 A value whose closing line sits at column 0 still returns `({}, [DOCUMENT])`, which hides every other field error. Examples are `allowed-tools: [` / `  Read` / `]` / `context: thread`, a closing `}`, or a lone closing `"`. PRD says `typed_fields` never returns DOCUMENT because of a value, and such a line cannot be a top-level key, so the open key should be listed and reading should continue | File: lib/frontmatter.py:87 | Task: 1
[ALICE] 🟡 The new tab handling in `_has_value_sign` (`:\t`), `_ONLY_PROPERTIES` and `_INDENTED_OR_ITEM` has no test: with all three reverted, the 1070 tests in lib/tests and audit-authoring/scripts still pass. Add cases such as `name :<tab>x` (must stay DOCUMENT), `&x<tab># note` followed by `- a`, and `-<tab>a` under an empty value | File: lib/frontmatter.py:187 | Task: 3
[ALICE] 🟡 `test_typed_reports_a_line_that_starts_with_a_tab_and_reads_no_key_from_it` hedges with `or`, so either outcome satisfies it. Assert the exact result `({}, [DOCUMENT])` | File: lib/tests/test_frontmatter_confinement.py:186 | Task: 3
[ALICE] ⚪ A blank line holding only a tab, or a tab-indented comment, between keys still discards the whole block (`name: x` / `<tab>` / `context: thread` gives DOCUMENT), although the PRD says a tab no longer discards the block | File: lib/frontmatter.py:82 | Task: 3
R1: fail
R2: fail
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

[BLAKE] 🟠 An unreadable `references/` still ends the validator in a PermissionError traceback when SKILL.md links into it (`[g](references/g.md)`). `_check_references` calls `full_path.exists()` unguarded and runs before the new guard. Reproduced with mode 000 under /usr/bin/python3 3.9.6 (README states 3.9+). On 3.15 there is no traceback, but it reports a false "Broken reference ... file not found". The test only covers `assets/` with no link. | File: skills/audit-authoring/scripts/validate_skill.py:236 | Task: 5
[BLAKE] 🟠 A closing `]`, `}` or `"` on its own column-0 line still returns `({}, [DOCUMENT])` because of a value. Example: `allowed-tools: [` / `  Read,` / `  Bash` / `]` / `context: thread`. The validator then only warns "<whole block>", skips every field check and hides the context error. The spec says `DOCUMENT` is never returned because of a value, only for an undelimitable block or an unreadable top-level key, and a lone closer is neither. | File: lib/frontmatter.py:87 | Task: 1
[BLAKE] 🟠 A line holding only a tab between keys (`name: demo` / `<tab>` / `context: thread`, also after a block scalar, flow value or nested map) discards the whole block, so the validator exits 0 with the context error hidden. A tab-indented comment (`<tab># note`) does the same. The spec says a tab no longer discards the block and a tab in a comment lists only its key. Neither line is an unreadable top-level key. | File: lib/frontmatter.py:87 | Task: 3
[BLAKE] 🟡 The stray rule misses plain text that starts with anything other than a letter, digit, `_ ( / $` or dash-letter. `.env files`, `+1 agreed`, `<tag> text`, `• use for x` and `— and more` (no colon) between keys give `({}, [DOCUMENT])` instead of `(None, [])`, so the validator passes with only a whole-block warning. The spec says a line that starts as plain text with no colon-space and no final colon is stray. | File: lib/frontmatter.py:181 | Task: 2
[BLAKE] ⚪ The tab-rule acceptance asks for the new cases in `lib/tests/test_frontmatter.py`. They are in `lib/tests/test_frontmatter_confinement.py`, which the PRD repository structure does not list and the Phase 0 exit-criteria command does not run. | File: lib/tests/test_frontmatter_confinement.py:73 | Task: 3

B1: fail
B2: pass
B3: fail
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
B15: fail
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

[BOB] 🟠 F1 `_is_stray` inherits the restricted scalar prefix grammar. `./guide:en` before `context: thread` returns `DOCUMENT`, hiding the context error despite having no value sign. | File: lib/frontmatter.py:194 | Task: 2
[BOB] 🟠 F2 `_has_value_sign` strips comments only after spaces. `name:x\t# note: y` returns `DOCUMENT` because the comment contains a colon-space, hiding subsequent field errors. | File: lib/frontmatter.py:186 | Task: 2
[BOB] 🟡 F3 `_is_stray` recognizes `- ` but misses `-\t`. A column-zero `-\titem` after a filled key discards the block despite the new tab separator rule. | File: lib/frontmatter.py:192 | Task: 3
[BOB] 🟡 F4 `PermissionError("denied")` has no `strerror`. The warning prints `assets/ could not be read: None` and loses the supplied reason. | File: skills/audit-authoring/scripts/validate_skill.py:247 | Task: 5
[BOB] 🟡 F5 `_KEY_AND_QUOTED` duplicates the scalar quote grammar and `_has_unquoted_tab` joins and reparses every value, including tab-free values. | File: lib/frontmatter.py:100 | Task: 3
[BOB] 🟡 F6 The required quoted-tab and unquoted-tab tests live outside the PRD's targeted parser test command. | File: lib/tests/test_frontmatter_confinement.py:87 | Task: 3
[BOB] 🟡 F7 `assert values is None or too_complex` accepts different parser verdicts for a leading tab. The recorded decision requires `DOCUMENT`. | File: lib/tests/test_frontmatter_confinement.py:186 | Task: general
[BOB] 🟡 F8 The new tab separators after a dash and an anchor lack regression cases. | File: lib/frontmatter.py:19 | Task: 3
[BOB] 🟡 F9 Mechanical replay reports 192 touched cases passing against the base, including forbidden-character cases. | File: lib/tests/test_frontmatter.py:210 | Task: general
[BOB] 🟡 F10 Mechanical replay reports 69 touched cases passing against the base, including unreadable-key and colon-line cases. | File: lib/tests/test_frontmatter_confinement.py:28 | Task: general
[BOB] 🟡 F11 Mechanical replay reports six timing cases passing against the base. | File: lib/tests/test_frontmatter_limits.py:26 | Task: general
[BOB] 🟡 F12 Mechanical replay reports three CLI cases passing against the base. | File: skills/audit-authoring/scripts/test_validate_skill.py:488 | Task: general
[BOB] 🟡 F13 Both new resource-directory control tests pass against the base. | File: skills/audit-authoring/scripts/test_validate_skill_resource_dirs.py:19 | Task: general

FIX:
- F1 — lib/frontmatter.py:194 — Separate plain-line recognition from scalar conversion. Cover punctuation-led plain text while preserving unsupported YAML key forms.
- F2 — lib/frontmatter.py:186 — Recognize both spaces and tabs before comments. Add a stray-line case with a colon inside the comment.
- F3 — lib/frontmatter.py:192 — Recognize both dash separators consistently. Test a tab-separated item after a filled key.
- F4 — skills/audit-authoring/scripts/validate_skill.py:247 — Use `exc.strerror or str(exc)` and test a message-only exception.
- F5 — lib/frontmatter.py:100 — Check for tabs before parsing quotes. Reuse the existing quoted scalar patterns to identify the exempt content.
- F6 — lib/tests/test_frontmatter_confinement.py:87 — Put the required tab cases in the named test file. Move supplementary cases out to preserve the file-size limit.
- F7 — lib/tests/test_frontmatter_confinement.py:186 — Assert the exact `({}, [DOCUMENT])` result for both inputs.
- F8 — lib/frontmatter.py:19 — Add cases for `tags:\n-\titem` and `tags: &x\t# note\n- item`, each followed by a readable key.

VERIFY:
- F9 — Compare the 192 passing replay node IDs against the rewritten whole-block assertions. Confirm every changed verdict fails against the base.
- F10 — Compare the 69 passing replay node IDs against the new confinement cases. Identify any claimed regression case that already passed.
- F12 — Check the replay node IDs for the four new CLI scenarios. Confirm each fails against the base for its intended reason.

KNOWN:
- F11 — The PRD explicitly retains timing coverage for previously readable values. Changing those expected results would weaken that requirement.
- F13 — Nonempty directories and regular files are unchanged control cases. Changing their expected behavior falls outside the resource-warning task.

R1: fail
R2: fail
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
D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Verification-check queue

No queue file.

Verdict: 16 findings
Tests: 2750 passed, 0 failed, 0 skipped (suite run this cycle)
