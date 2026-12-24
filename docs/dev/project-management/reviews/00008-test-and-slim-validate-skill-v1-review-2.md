---
prd: docs/dev/project-management/prds/wip/00008-test-and-slim-validate-skill-v1.md
review: 2
date: 2026-12-25
head_sha: 2454b6f2ed59157d7f0d42ce78707385e04f793d
codex_thread_id: 01a2a97f-eb84-7a21-a54e-0e61966fa50f
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 38934c16
  carl: 0ae5cb87
  carl_retry: e6b709cc
---

# Review: 00008-test-and-slim-validate-skill-v1

Diff range: `5907b9b6ef5d2b9542c3af74b7f51bb915916290..2454b6f2ed59157d7f0d42ce78707385e04f793d`

codex_rung_guard: not fired

## Review Summary

Incremental review of rework tasks 6 to 8 against PRD 00008. No critical finding, four high.

- Alice, Blake and Bob (codex, resumed thread, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- Cycle 1 findings R1 to R9: Alice reports all nine resolved. The orchestrator re-ran R1 to R6 with a direct probe of `typed_fields` and all six are fixed.
- The orchestrator reproduced all four high findings at HEAD, then ran the same inputs against the pre-rework parser (5907b9b). `allowed-tools: [Bash(git:*), Read]` listed only its key there and discards the whole block now, so that one is a **regression from the cycle 1 rework**. The other three gave the same result before the rework.
- Alice found no high problem: her comparison with PyYAML covered wrong values and wrong `None` results, not blocks that fall back to the whole-block warning.
- **Consolidation was corrected model-side.** `consolidate_findings.py` merged two pairs of distinct Blake findings in `lib/frontmatter.py` (tab handling into the open-quote row, the `typed_fields` contract into the `name:x` row). The table separates them.
- `review-stage` could not parse the pytest summary. The counts below come from `autopilot verify` through a wrapper that prints the counts line.
- Verification queue: none written. No lens raised a VERIFY item.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [1/3] | 🟠 | One unreadable construct discards every frontmatter field. Name, description, typed-field and ALLOWED_FIELDS checks are all skipped, the warning names no key, and the CLI exits 0. Reproduced on valid YAML with `context: thread` plus `colour: red`, plus nested `metadata:` containing `the users' guide` or `5" disk`: result is only `<whole block>`, no errors. An odd apostrophe in a nested `hooks:` command does the same. The spec requires listing only the affected key and still checking the rest | lib/frontmatter.py:134 | general | BLAKE |
| R2 | [1/3] | 🟠 | Any tab, even inside a quoted string, returns `({}, [DOCUMENT])`. Valid YAML `description: "TODO<tab>x"` with `context: thread` reports no errors and exits 0, so both errors are lost | lib/frontmatter.py:89 | general | BLAKE |
| R3 | [1/3] | 🟠 | A top-level line that is not `key:` form returns too-complex instead of the specified `None`. Frontmatter `name:x` parses as a plain string in YAML, so it is not a mapping, yet it now warns and exits 0 instead of "Frontmatter must be a YAML dictionary" with exit 1. The tests pin this behaviour (lib/tests/test_frontmatter.py:456) | lib/frontmatter.py:104 | general | BLAKE |
| R4 | [1/3] | 🟠 | A closed `allowed-tools: [Bash(git:*), Read]` still suppresses unrelated errors. `_FLOW_STEP` excludes `:*` from plain text and cannot consume it as a separator. Recognize this plain scalar and test that `context: thread` remains an error. | lib/frontmatter.py:40 | 6 | BOB |
| R5 | [2/3] | 🟡 | An unreadable `scripts/`, `references/` or `assets/` directory crashes with a `PermissionError` traceback (reproduced with mode-000 `assets/`). `iterdir()` is unguarded | skills/audit-authoring/scripts/validate_skill.py:243 | general | ALICE, BLAKE |
| R6 | [1/3] | 🟡 | Invalid YAML such as `description: "Does` (unterminated quote) or `context: thread<tab>` now gives only a warning and exit 0. A YAML loader rejects these, so the verdict and exit code are weaker than a load-and-report validator gives | lib/frontmatter.py:135 | general | BLAKE |
| R7 | [1/3] | 🟡 | Plain digits with a leading zero or over 18 digits are not read as int, against "int (plain digits, so wrong-typed fields keep today's verdicts)". `effort: 007` yields only a too-complex warning and exit 0, not the effort error | lib/frontmatter.py:24 | general | BLAKE |
| R8 | [1/3] | 🟡 | The `typed_fields` contract differs from the spec. Values may be `None`, and the too-complex list may hold the sentinel `""` (`DOCUMENT`), which is not a top-level key. The validator prints it as a new `<whole block>` string | lib/frontmatter.py:79 | general | BLAKE |
| R9 | [1/3] | 🟡 | A hostile SKILL.md link with a 300-character target crashes with an `OSError: File name too long` traceback on Python 3.13 (reproduced); CI also runs 3.10. `full_path.exists()` is unguarded | skills/audit-authoring/scripts/validate_skill.py:236 | general | BLAKE |
| R10 | [1/3] | 🟡 | `_is_closed` compares total bracket counts in plain text. A nested `note: x][` passes despite the unmatched closing bracket. Check delimiter order and pairing to enforce the amended contract. | lib/frontmatter.py:254 | 6 | BOB |
| R11 | [1/3] | 🟡 | The nested block-scalar branch has no dedicated regression test. Add a nested literal containing an unmatched quote and bracket, followed by a sibling and an invalid top-level context. Assert that only the nested key is complex. | lib/frontmatter.py:233 | 6 | BOB |
| R12 | [1/3] | 🟡 | The bootstrap checks only the directory. An incomplete installation containing an empty `lib/` still reaches a raw import traceback. Check for `frontmatter.py` and extend the missing-library subprocess test to cover this case. | skills/audit-authoring/scripts/validate_skill.py:20 | 7 | BOB |
| R13 | [1/3] | 🟡 | `may_spill` constructs a tuple of individual characters on every call and combines it with a list-valued condition. Use `raw.startswith()` with a constant tuple of prefixes and an explicit boolean for the body. | lib/frontmatter.py:133 | 6 | BOB |
| R14 | [1/3] | 🟡 | Five new timing cases pass against the previous parser. Add a long closed flow value containing a quoted hash so the performance test also exercises the repaired parsing path and fails against the previous implementation. | lib/tests/test_frontmatter_limits.py:26 | 6 | BOB, mech-check |
| R15 | [1/3] | 🟡 | 199 touched tests pass against the pre-change code: test_typed_lists_the_key_of_a_too_complex_scalar +193 more. | lib/tests/test_frontmatter.py | general | mech-check |
| R16 | [1/3] | ⚪ | The new Fixed entry describes changes against unreleased code. 0.2.2 parsed with PyYAML, so a stray line was already an error there and one wrapped value hid nothing. Drop this bullet and let the "no longer needs PyYAML" bullet above cover the parser | CHANGELOG.md:31 | 6 | ALICE |
| R17 | [1/3] | ⚪ | The link regex is quadratic on a long run of `[`: 20k characters take 0.84 s and time roughly quadruples per doubling, so a large hostile SKILL.md can stall the audit | skills/audit-authoring/scripts/validate_skill.py:232 | general | BLAKE |
| R18 | [1/3] | ⚪ | The repo-skills fixture test checks only for errors and "too complex" text, not the full (errors, warnings) lists the Risks section asks for. It asserts `len > 0`, so fixtures can disappear unnoticed (the PRD expects "eight-plus"; 7 skill directories exist) | skills/audit-authoring/scripts/test_validate_skill.py:661 | general | BLAKE |

## Alice

[ALICE] ⚪ The new Fixed entry describes changes against unreleased code. 0.2.2 parsed with PyYAML, so a stray line was already an error there and one wrapped value hid nothing. Drop this bullet and let the "no longer needs PyYAML" bullet above cover the parser | File: CHANGELOG.md:31 | Task: 6
[ALICE] ⚪ Pre-existing and outside this rework: an unreadable `scripts/`, `references/` or `assets/` directory still ends in a PermissionError traceback, because `iterdir()` is unguarded (same class as prior R8; found by reading, not run) | File: skills/audit-authoring/scripts/validate_skill.py:243 | Task: general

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

[BLAKE] 🟠 One unreadable construct discards every frontmatter field. Name, description, typed-field and ALLOWED_FIELDS checks are all skipped, the warning names no key, and the CLI exits 0. Reproduced on valid YAML with `context: thread` plus `colour: red`, plus nested `metadata:` containing `the users' guide` or `5" disk`: result is only `<whole block>`, no errors. An odd apostrophe in a nested `hooks:` command does the same. The spec requires listing only the affected key and still checking the rest | File: lib/frontmatter.py:134 | Task: general
[BLAKE] 🟠 Any tab, even inside a quoted string, returns `({}, [DOCUMENT])`. Valid YAML `description: "TODO<tab>x"` with `context: thread` reports no errors and exits 0, so both errors are lost | File: lib/frontmatter.py:89 | Task: general
[BLAKE] 🟠 A top-level line that is not `key:` form returns too-complex instead of the specified `None`. Frontmatter `name:x` parses as a plain string in YAML, so it is not a mapping, yet it now warns and exits 0 instead of "Frontmatter must be a YAML dictionary" with exit 1. The tests pin this behaviour (lib/tests/test_frontmatter.py:456) | File: lib/frontmatter.py:104 | Task: general
[BLAKE] 🟡 Invalid YAML such as `description: "Does` (unterminated quote) or `context: thread<tab>` now gives only a warning and exit 0. A YAML loader rejects these, so the verdict and exit code are weaker than a load-and-report validator gives | File: lib/frontmatter.py:135 | Task: general
[BLAKE] 🟡 Plain digits with a leading zero or over 18 digits are not read as int, against "int (plain digits, so wrong-typed fields keep today's verdicts)". `effort: 007` yields only a too-complex warning and exit 0, not the effort error | File: lib/frontmatter.py:24 | Task: general
[BLAKE] 🟡 The `typed_fields` contract differs from the spec. Values may be `None`, and the too-complex list may hold the sentinel `""` (`DOCUMENT`), which is not a top-level key. The validator prints it as a new `<whole block>` string | File: lib/frontmatter.py:79 | Task: general
[BLAKE] 🟡 A hostile SKILL.md link with a 300-character target crashes with an `OSError: File name too long` traceback on Python 3.13 (reproduced); CI also runs 3.10. `full_path.exists()` is unguarded | File: skills/audit-authoring/scripts/validate_skill.py:236 | Task: general
[BLAKE] 🟡 An unreadable `scripts/`, `references/` or `assets/` directory crashes with a `PermissionError` traceback (reproduced with mode-000 `assets/`). `iterdir()` is unguarded | File: skills/audit-authoring/scripts/validate_skill.py:243 | Task: general
[BLAKE] ⚪ The link regex is quadratic on a long run of `[`: 20k characters take 0.84 s and time roughly quadruples per doubling, so a large hostile SKILL.md can stall the audit | File: skills/audit-authoring/scripts/validate_skill.py:232 | Task: general
[BLAKE] ⚪ The repo-skills fixture test checks only for errors and "too complex" text, not the full (errors, warnings) lists the Risks section asks for. It asserts `len > 0`, so fixtures can disappear unnoticed (the PRD expects "eight-plus"; 7 skill directories exist) | File: skills/audit-authoring/scripts/test_validate_skill.py:661 | Task: general

B1: fail
B2: fail
B3: fail
B4: pass
B5: fail
B6: fail
B7: pass
B8: pass
B9: pass
B10: fail
B11: pass
B12: pass
B13: pass
B14: fail
B15: pass
B16: pass
B17: pass
B18: fail
B19: fail

## Bob

FIX:
- [BOB] 🟠 A closed `allowed-tools: [Bash(git:*), Read]` still suppresses unrelated errors. `_FLOW_STEP` excludes `:*` from plain text and cannot consume it as a separator. Recognize this plain scalar and test that `context: thread` remains an error. | File: lib/frontmatter.py:40 | Task: 6
- [BOB] 🟡 `_is_closed` compares total bracket counts in plain text. A nested `note: x][` passes despite the unmatched closing bracket. Check delimiter order and pairing to enforce the amended contract. | File: lib/frontmatter.py:254 | Task: 6
- [BOB] 🟡 The nested block-scalar branch has no dedicated regression test. Add a nested literal containing an unmatched quote and bracket, followed by a sibling and an invalid top-level context. Assert that only the nested key is complex. | File: lib/frontmatter.py:233 | Task: 6
- [BOB] 🟡 The bootstrap checks only the directory. An incomplete installation containing an empty `lib/` still reaches a raw import traceback. Check for `frontmatter.py` and extend the missing-library subprocess test to cover this case. | File: skills/audit-authoring/scripts/validate_skill.py:20 | Task: 7
- [BOB] 🟡 `may_spill` constructs a tuple of individual characters on every call and combines it with a list-valued condition. Use `raw.startswith()` with a constant tuple of prefixes and an explicit boolean for the body. | File: lib/frontmatter.py:133 | Task: 6
- [BOB] 🟡 Five new timing cases pass against the previous parser. Add a long closed flow value containing a quoted hash so the performance test also exercises the repaired parsing path and fails against the previous implementation. | File: lib/tests/test_frontmatter_limits.py:26 | Task: 6

VERIFY:
- (none)

KNOWN:
- (none)

R1: fail
R2: fail
R3: pass
R4: pass
R6: pass
R7: fail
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

Verdict: 18 findings
Tests: 1054 passed, 0 failed, 0 skipped (suite run this cycle)
