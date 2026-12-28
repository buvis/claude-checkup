---
prd: docs/dev/project-management/prds/wip/00017-add-fix-findings-apply-layer-v1.md
review: 2
date: 2026-12-28
head_sha: d1d3ac2a15850caab1c331ce823aae2c2e997c6e
codex_thread_id: 01a2bcee-8835-75e0-85b9-a6fd169aa6db
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 08797388
  carl: 174fed22
---

# Review: 00017-add-fix-findings-apply-layer-v1

Diff range: `e08a56bd0b4a6737803229655b7d5c819f0f2888..d1d3ac2a15850caab1c331ce823aae2c2e997c6e`

codex_rung_guard: not fired

## Review Summary

Reviewed: 10 completed tasks (incremental: the rework of tasks 9 and 10)
PRDs checked: 00017-add-fix-findings-apply-layer-v1

### Agent Status

- Alice: available (consensus lens)
- Blake: available (blind lens)
- Bob: available (codex, doubt and de-slop lens, resumed thread)
- Carl: unavailable. Two runs ended with exit 1: backend copilot, "Model gemini-3.8-flash is not available". This change has no user interface.

Alice checked the six reworked findings of cycle 1 (R1, R2, R5, R6, R9, R10 of that file): all are resolved in the code.

Mechanical test checks: 0 tautological shapes in 46 tests; fail-first replay ran 20 touched tests, 20 failed against the base.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟡 | The `_restore` half of the spelling fix has no test. In a temp copy, reverting it to `destination.casefold()` still passed all fix-findings tests (1029 passed, 1 skipped). Add an undo test where a hand-written line names the same trash path through another spelling of the config dir, and expect "another line names this trash path" // The alias regression test never exercises the new duplicate-destination check in `_restore`. Its second undo takes the source-present, destination-absent branch. Add a fixture with the destination still present and another journal line naming it through a config alias. Assert refusal and unchanged files. | skills/fix-findings/scripts/fix_findings.py:654 | 9 | ALICE, BOB |
| R2 | [2/3] | 🟡 | `test_fragment_that_cannot_be_taken_back_is_said` does not check that the fragment is reported: `assert set(outputs[1]) - set(outputs[0])` accepts any difference. In a temp copy, a bare `os.ftruncate` with no fragment message (the truncate error replaces the disk-full error) still passed all 53 tests of the file. Assert that the failing-truncate run's stderr holds "No space left on device" and "a fragment of the line" // `test_fragment_that_cannot_be_taken_back_is_said` accepts any difference between two output sets. An unrelated diagnostic satisfies the assertion. Keep the failed-truncation case and assert the recovery warning directly. The preceding test already covers successful truncation. | skills/fix-findings/scripts/test_fix_findings_apply_journal.py:457 | 9 | ALICE, BOB |
| R3 | [1/3] | 🟠 | The alias fix drops the entire config prefix and the opening delimiter. A journal entry for a different config directory with the same dated trash suffix now blocks a valid move or undo. Extract quoted or arrow-delimited destinations and compare their resolved config directories. Test unrelated directories alongside aliases. | skills/fix-findings/scripts/fix_findings.py:242 | 9 | BOB |
| R4 | [1/3] | 🟠 | Failed truncation leaves the original recovery problem unresolved. A fragment containing the quoted destination blocks undo even after the operator adds the printed line. Report the original journal length and truncation error, and instruct the operator to repair the incomplete tail before adding the line. Test a partial write through the destination and failed truncation. | skills/fix-findings/scripts/fix_findings.py:304 | 9 | BOB |
| R5 | [1/3] | 🟡 | `names_trash_path` now has two modes chosen by a string prefix, and production uses only one. Both callers (lines 361 and 654) pass a below-config path, so the quoted/arrow branch runs only in tests (skills/fix-findings/scripts/test_fix_findings_paths.py:357-379), whose `/x{TRASHED}` non-match cases describe a rule production no longer has. Simpler: take only the below-config path (`return f'{below}"' in line or f"{below} (pipe) " in line`), derive it in one helper instead of twice (lines 360 and 652), and give those tests below-config inputs | skills/fix-findings/scripts/fix_findings.py:242 | 9 | ALICE |
| R6 | [1/3] | 🟡 | Any word with a slash that is not an existing project path counts as "runs in an unknown folder". A hook such as `curl -s https://ntfy.sh/mytopic -d done` or `echo "update tests and/or docs"` therefore blocks every move. The spec limits "unclear" to wildcards, unknown variables, command substitution and an unknown run folder (probe confirmed) | skills/fix-findings/scripts/fix_findings.py:402 | general | BLAKE |
| R7 | [1/3] | 🟡 | The post-move verification failure test checks only the journal prefix. It would pass if the unverified move also received a journal line. Assert exact journal contents containing only the first verified move. | skills/fix-findings/scripts/test_fix_findings_apply_journal.py:507 | 9 | BOB |
| R8 | [1/3] | ⚪ | A missing project dir now exits 2, but the exit code table names only "missing config dir". Change it to "missing config dir or project dir" | skills/fix-findings/SKILL.md:88 | 9 | ALICE |
| R9 | [1/3] | ⚪ | Settings values other than hooks and statusLine are only searched for the literal name. With `apiKeyHelper: "sh $CLAUDE_CONFIG_DIR/hooks/oldg*.py"` or a wildcard in an `env` value, `--plan` still reports `would apply 1` for hooks/oldguard.py, although the settings "may name" it. The `not checked:` line does not mention this (probe confirmed) | skills/fix-findings/scripts/fix_findings.py:374 | general | BLAKE |

The script gave 11 rows. Two pairs named the same defect in other words, so they were joined by hand (R1 and R2, the two texts are divided by `//`).

### Auto-dismissed (ledger)

- [BLAKE] 🟡 A settings file is matched as a literal string, so a dict target that spells an active file as `~/...` (or any other way) sends every trash move to "apply by hand" with "run this from the project of ~/cfg/settings.json", although it is the active file. This applies to any action type, including the spec's "trash-path plus permission grant" case, and the manifest schema does not document it (probe confirmed) | File: skills/fix-findings/scripts/fix_findings.py:380 — single-voice
- [BLAKE] 🟡 A quoted hook argument over 255 bytes with no slash, wildcard or variable (a long `echo` reminder) raises ENAMETOOLONG in the presence check. Every move goes by hand with "a check failed: OSError: File name too long", which names neither the settings file nor the event, so the user cannot find the cause (probe confirmed; skills/fix-findings/scripts/test_fix_findings_needed.py:255 pins the behavior) | File: skills/fix-findings/scripts/fix_findings.py:414 — single-voice
- [BLAKE] ⚪ Moves use `os.rename`, which silently replaces an existing file, and "never overwrite" rests only on an earlier check. On apply, the trash path is checked before the settings and file searches and not again before the move. Undo has the same check-then-act gap on the source, where the journaled `mv -n` would not overwrite | File: skills/fix-findings/scripts/fix_findings.py:546 — single-voice
- [BLAKE] ⚪ A skill, agent or command definition whose frontmatter the strict reader cannot parse blocks every move, not only one with `hooks`. Examples are a command whose only key is `argument-hint: [pr-number]` and an agent with `description: Use when: reviewing` (probe confirmed) | File: skills/fix-findings/scripts/fix_findings.py:221 — single-voice
- [BLAKE] ⚪ `--config-dir` and `--project-dir` are flags beyond the CLI that the PRD lists (`--plan`/`--apply`/`--undo`). They follow the sibling tombstones script, so this is a literal B7 miss rather than a harm | File: skills/fix-findings/scripts/fix_findings.py:727 — single-voice

## Decision notes

No critical finding. Two high findings, both discarded with a probe (docs/dev/tmp/probe_c2.py):

- R3: the approved design has this case in its undo state table: a second journal line that names the trash path is `not restored`, with that line printed. Probed: undo prints the line in the way, nothing is lost, and undo works after that line is removed. A line of another config dir gets into this journal only when a person puts it there, and then the tool refuses, the safe side.
- R4: the approved design has this case in its undo state table: a second journal line that names the trash path is `not restored`, with that line printed. Probed: undo prints the line in the way, nothing is lost, and undo works after that line is removed. It needs two disk errors in one step, and the error text says that a fragment can be in the journal.

Swept after convergence: R1 and R2 (two reviewers each, both add a test or make one stricter).

Every other row has one voice and is medium or low, so it is discarded per the gate rule and stored in the ledger.

Still deferred from cycle 1: the non-ASCII undo test on Linux.

## Alice

Findings: R1, R2, R5, R8.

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

## Blake

Findings: R6, R9, and five that the ledger dismissed.

B1: fail
B2: pass
B3: pass
B4: pass
B5: pass
B6: pass
B7: fail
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

Findings: R1, R2, R3, R4, R7. Buckets: 5 FIX, 0 VERIFY, 0 KNOWN.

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

Verdict: 9 findings

Tests: 4009 passed, 0 failed, 1 skipped (reused from last-verification.json at a6d040a)
