---
prd: docs/dev/project-management/prds/wip/00008-test-and-slim-validate-skill-v1.md
review: 1
date: 2026-12-24
head_sha: 5907b9b6ef5d2b9542c3af74b7f51bb915916290
codex_thread_id: 01a2a97f-eb84-7a21-a54e-0e61966fa50f
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 0ec0d2b8
  carl: 68d70c2f
---

# Review: 00008-test-and-slim-validate-skill-v1

Diff range: `fb84b0452591d55685910c229b084e55c7be3628..5907b9b6ef5d2b9542c3af74b7f51bb915916290`

codex_rung_guard: not fired

## Review Summary

Reviewed: 5 completed tasks against PRD 00008. No critical finding, six high.

- Alice, Blake and Bob (codex, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **Consolidation was corrected model-side.** `consolidate_findings.py` matched citations after it stripped their line suffixes and merged distinct defects in `lib/frontmatter.py`: Blake's two high findings disappeared into the tagged-value row, and Bob's block-marker finding into the wrapped-value row. The table below separates them and pairs the README, `exists()` and bootstrap findings that name the same defect.
- The orchestrator reproduced R1 to R6 with a direct probe of `typed_fields`.
- The first staging of this cycle ran no tests: the `pytest` shim resolves to Python 3.15, which has no pytest. The cycle was restaged with Python 3.14.6; the fail-first replay and the counts below come from that interpreter.
- Bob's VERIFY item names no exact command, so it was not queued as a check (not queued: command shape). It is R14.
- Not covered by R3: quoted or dotted keys (`"colour": red`) and an unclosed `[Read` still give the whole-block warning, so an unknown field there is not named. The warning is visible, not silent.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟠 | A readable-by-shape but unsupported value discards the whole block instead of only its key: an unquoted plain value wrapped onto indented lines, and a one-line double-quoted value with backslash escapes. Name, unknown-field, TODO and typed-field checks all stop and the exit code is 0 (reproduced: `description: one` + indented `two` + `context: thread` gives only the whole-block warning). The PRD wants the key listed and the field check still run. Fix: list only the key (`_Unread.KEY`) when the value provably ends before the next column-0 key; keep DOCUMENT when a quote or bracket may still be open. Update the pinned tests and the design doc, which had accepted the DOCUMENT rule. | lib/frontmatter.py:108 | 2 | ALICE, BLAKE |
| R2 | [2/3] | 🟠 | A tagged quoted value that wraps to column 0 (`description: !!str "first` then `context: thread"`) is read as two keys, so the validator raises a false `context must be 'fork'` error (reproduced; recorded as a known gap in assumptions.md). Fix: return DOCUMENT when a tagged value may continue on later lines, for example by adding `!` to the `"[{&*"` spill check. | lib/frontmatter.py:165 | 2 | ALICE, BOB |
| R3 | [2/3] | 🟠 | A stray top-level line that is not in `key:` form after a valid key (`name: demo`, `description: ok`, `just text`) returns the DOCUMENT marker, so invalid YAML that used to be an error now gives a warning and exit 0. The PRD says the dict is `None` for such a block, and forbids severity changes. Fix: return `(None, [])` for a column-0 plain line without a colon once every earlier value is known to be closed; update the pinned test (lib/tests/test_frontmatter.py:411) and the design doc. | lib/frontmatter.py:84 | 2 | ALICE, BLAKE |
| R4 | [1/3] | 🟠 | A closed flow mapping with a quoted hash, `metadata: {note: "Issue #123"}`, becomes DOCUMENT because `_read_scalar` cuts the value at the hash inside the quotes. This suppresses unrelated errors such as `context: thread` (reproduced). Recognize comments outside quotes only and add a regression test. | lib/frontmatter.py:160 | 2 | BOB |
| R5 | [1/3] | 🟠 | `_may_spill` counts quotes and brackets inside quoted strings, so the valid `metadata: {author: "O'Brien"}` becomes DOCUMENT and suppresses every other field check (reproduced). Track quote boundaries when deciding whether a value is closed. | lib/frontmatter.py:175 | 2 | BOB |
| R6 | [1/3] | 🟠 | An unsupported block marker with an indented body, `description: >2` then indented `text`, becomes DOCUMENT and suppresses unrelated errors (reproduced). Consume the indented body and list only the key, as the contract says for any other value that starts with a block character. | lib/frontmatter.py:100 | 2 | BOB |
| R7 | [2/3] | 🟡 | README still lists `PyYAML` as a requirement for the skill validator, which is now stdlib-only. Delete the bullet and add `audit-authoring` to the `python3` bullet. | README.md:74 | 3 | ALICE, BLAKE |
| R8 | [2/3] | 🟡 | `skill_md.exists()` runs outside the exception handler. On Python 3.10-3.13 a skill directory without search permission raises an uncaught PermissionError traceback (reproduced by Blake on 3.13), and CI includes 3.10. Read directly and handle FileNotFoundError separately before OSError. | skills/audit-authoring/scripts/validate_skill.py:59 | 5 | BLAKE, BOB |
| R9 | [2/3] | 🟡 | The lib bootstrap departs from the pattern the PRD names (`audit_config.py:18-24`): it has no fail-loud guard for a missing `lib/`, so a partial install ends in a raw ModuleNotFoundError traceback, and it inserts the path without the membership check. Restore both. | skills/audit-authoring/scripts/validate_skill.py:19 | 3 | ALICE, BOB |
| R10 | [1/3] | 🟡 | Plain strings that start with a digit or punctuation are listed as too complex, although the PRD says plain scalars are strings. `description: 3 ways TODO ` plus 2000 characters exits 0, so the TODO and length errors are lost. | lib/frontmatter.py:168 | general | BLAKE |
| R11 | [1/3] | 🟡 | The permission test skips when the process can read mode-000 files. Replace the setup with a scoped `Path.read_text` monkeypatch that raises PermissionError, so coverage is deterministic. | skills/audit-authoring/scripts/test_validate_skill.py:498 | 5 | BOB |
| R12 | [1/3] | 🟡 | The standalone unquoted-colon test repeats a fixture already in CASES with a weaker assertion. Remove the redundant test. | skills/audit-authoring/scripts/test_validate_skill.py:331 | 3 | BOB |
| R13 | [1/3] | 🟡 | The characterization table covers an invalid context string but omits the wrong-type context case. Add `context: 3` with its exact findings. | skills/audit-authoring/scripts/test_validate_skill.py:212 | 1 | BOB |
| R14 | [1/3] | 🟡 | The supplied differential-check results do not establish coverage of quoted delimiters and multiline tagged values. Compare `typed_fields` with `yaml.safe_load` on the parser cases above. | lib/frontmatter.py:60 | 2 | BOB |
| R15 | [1/3] | 🟡 | 49 touched tests pass against the pre-change code: test_skill_yields_exact_findings +43 more. | skills/audit-authoring/scripts/test_validate_skill.py | general | mech-check |
| R16 | [1/3] | ⚪ | `typed_fields` returns `None` as a dict value for bare or null keys, and its annotation adds `None`. The PRD signature has no `None` value. | lib/frontmatter.py:60 | general | BLAKE |
| R17 | [1/3] | ⚪ | The PRD lists the field allowlist as its own helper, but the check is inlined in `_parse_frontmatter` with shape checking and the complexity warning. | skills/audit-authoring/scripts/validate_skill.py:94 | general | BLAKE |

## Alice

Five findings: one high-group item (R1, raised at medium), R2, R3 and R9 (raised at low), and R7.

R1: pass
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

## Blake

Seven findings: R1 and R3 at high, R7 and R10 at medium, R8, R16 and R17 at low.

B1: fail
B2: fail
B3: fail
B4: pass
B5: fail
B6: pass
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

FIX: R2, R4, R5 and R6 at high; R8, R9, R11, R12 and R13 at medium.

VERIFY: R14.

KNOWN:
- (none)

R1: fail
R2: pass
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

Verdict: 17 findings
Tests: 859 passed, 0 failed, 0 skipped (suite run this cycle)
