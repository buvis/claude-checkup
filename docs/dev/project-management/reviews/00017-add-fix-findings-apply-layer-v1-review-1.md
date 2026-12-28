---
prd: docs/dev/project-management/prds/wip/00017-add-fix-findings-apply-layer-v1.md
review: 1
date: 2026-12-28
head_sha: e08a56bd0b4a6737803229655b7d5c819f0f2888
codex_thread_id: 01a2bcee-8835-75e0-85b9-a6fd169aa6db
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 5baf125e
  carl: f9d638a2
---

# Review: 00017-add-fix-findings-apply-layer-v1

Diff range: `ff025fb32a05915b11c7b88a8aecbd3e3c8dfcec..e08a56bd0b4a6737803229655b7d5c819f0f2888`

codex_rung_guard: not fired

## Review Summary

Reviewed: 8 completed tasks
PRDs checked: 00017-add-fix-findings-apply-layer-v1

### Agent Status

- Alice: available (consensus lens)
- Blake: available (blind lens)
- Bob: available (codex, doubt and de-slop lens)
- Carl: unavailable. Two runs ended with exit 1: backend copilot, "Model gemini-3.8-flash is not available". This change has no user interface.

Mechanical test checks: 0 tautological shapes in 256 tests; fail-first replay ran 111 touched tests, 111 failed against the base.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟡 | `_entry`, `_register` and `_hook` near-duplicate the helpers in skills/audit-tombstones/scripts/test_tombstones.py:37-49; import them as test_tombstones_reads.py already does | skills/audit-tombstones/scripts/test_tombstones_manifest.py:38 | 7 | ALICE, BOB |
| R2 | [1/3] | 🟠 | Journal destination checks compare path spellings. Apply through a config symlink, undo, then apply through the real config path on the same UTC day. The earlier undo can restore the later run's item. Compare destinations using the resolved config directory while retaining the original journal text. Test both spellings across runs. | skills/fix-findings/scripts/fix_findings.py:344 | 5 | BOB |
| R3 | [1/3] | 🟠 | `_journal_problem` checks the open descriptor's link count but never checks that the journal path still names that descriptor. Renaming the journal before locking preserves one hard link and lets apply write to the displaced file. Compare `os.fstat` and `os.lstat` identities under the lock. Test a rename before locking in both modes. | skills/fix-findings/scripts/fix_findings.py:263 | 5 | BOB |
| R4 | [1/3] | 🟠 | `_restore` returns success for a present source and absent destination before validating the source parent. A replacement `hooks` symlink pointing to an unrelated file can therefore conceal an emptied trash. Validate the source parent before evaluating the state table. | skills/fix-findings/scripts/fix_findings.py:623 | 6 | BOB |
| R5 | [1/3] | 🟠 | A partial journal write followed by an error can leave a fragment containing the quoted destination. Adding the printed recovery line then makes `_restore` reject it as a duplicate. Preserve the original journal size and remove the incomplete append under the lock, reporting any rollback failure. Test a short write followed by `ENOSPC` and recovery. | skills/fix-findings/scripts/fix_findings.py:291 | 5 | BOB |
| R6 | [1/3] | 🟠 | `_move` loses the recovery line when rename succeeds but a subsequent presence check raises `OSError`. The item can be in trash without a journal entry or recovery instructions. Separate rename failure from verification failure and report the possible move and recovery line. Test a failing post-rename `lstat`. | skills/fix-findings/scripts/fix_findings.py:526 | 5 | BOB |
| R7 | [1/3] | 🟠 | `_decide` excludes previously moved paths from the live apply search. If an earlier dispatcher reappears and names the next target, apply ignores it and moves the dependency. Exclude prior moves only during planning. Test recreation between actions. | skills/fix-findings/scripts/fix_findings.py:504 | 5 | BOB |
| R8 | [1/3] | 🟠 | A dangling `hooks/reader` link to the absent journal blocks planning. Apply creates the journal before scanning, making the link readable and allowing a move the plan withheld. Treat search entries that lead to the journal consistently in both modes. Test this case with an unchanged initial tree. | skills/fix-findings/scripts/fix_findings.py:600 | 5 | BOB |
| R9 | [1/3] | 🟠 | `main` accepts a nonexistent project directory. A typo silently removes the project's settings and hook definitions from the safety checks. Require an existing project directory before any mode and test missing directories and dangling links. | skills/fix-findings/scripts/fix_findings.py:716 | 4 | BOB |
| R10 | [1/3] | 🟠 | Default `os.makedirs` permissions can widen access to trashed files. With a searchable config directory, private `hooks` directory and umask `022`, a readable hook becomes accessible through newly created trash directories. Create private trash directories and refuse an existing destination hierarchy that would widen access. Test directory modes. | skills/fix-findings/scripts/fix_findings.py:530 | 5 | BOB |
| R11 | [1/3] | 🟡 | `--plan`/`--apply` drop the reason for an unusable journal or manifest: a journal over 5 MiB prints only `error: cannot read the journal: OSError`, and an over-size or folder manifest prints only `cannot read the manifest: OSError` (all reproduced). `read_limited` raises OSError with no strerror (skills/audit-tombstones/scripts/tombstones.py:93, :99) and `_error_text` keeps only the class (skills/fix-findings/scripts/fix_findings.py:486-487). Name the path and "not a regular file of at most MAX_BYTES bytes" for these two reads, and keep errno unset because `_searched_text` depends on it | skills/fix-findings/scripts/fix_findings.py:269 | 4 | ALICE |
| R12 | [1/3] | 🟡 | The list of active settings files is built three times, and `tombstones.settings_commands` hardcodes the two names instead of sharing `SETTINGS_NAMES`. If one list changes, `settings_lead_inside` and check 5 drift from what the scan reads. Add one `settings_paths(config, project_dir)` helper in tombstones.py and use it at skills/audit-tombstones/scripts/tombstones.py:212-213 and fix_findings.py:202-205 and :364-365 | skills/fix-findings/scripts/fix_findings.py:364 | 4 | ALICE |
| R13 | [1/3] | 🟡 | The "trash path leads through something that is no real folder" loop over `parents[:3]`, message included, is duplicated in `_check_trash` (fix_findings.py:350-352) and `_restore` (:635-637). Use one helper that takes the destination and the allowed kinds | skills/fix-findings/scripts/fix_findings.py:635 | 6 | ALICE |
| R14 | [1/3] | 🟡 | Only hook and statusLine commands are checked for unclear text, so a wildcard or unknown variable in another live settings command (apiKeyHelper, fileSuggestion, awsAuthRefresh, otelHeadersHelper) does not stop a move. In a fixture, `"apiKeyHelper": "sh $HOME/config/hooks/o*.sh"` let `--apply` trash hooks/old.sh, against "the settings ... may name", and the `not checked:` line does not mention these keys | skills/fix-findings/scripts/fix_findings.py:361 | general | BLAKE |
| R15 | [1/3] | 🟡 | A permission grant whose target object has a `file` that is not the exact absolute active path (for example `~/.claude/settings.json`) refuses every trash move in the manifest with "run this from the project of ~/.claude/settings.json". The loop checks every action type, and this breaks the PRD edge case "the move applied, grant printed under apply by hand" (reproduced) | skills/fix-findings/scripts/fix_findings.py:366 | general | BLAKE |
| R16 | [1/3] | 🟡 | Ordinary hook commands count as unclear and block every move: a URL (`curl https://example.com/ping`), `echo yes/no`, a sed expression (any word with `/` that is no path in the project) or a `[ -f x ]` test (all reproduced). The PRD names only a wildcard, an unknown variable, a command substitution or an unknown folder, and the reason does not say which word caused it | skills/fix-findings/scripts/fix_findings.py:389 | general | BLAKE |
| R17 | [1/3] | 🟡 | A quoted string over 255 bytes in a live hook command (a long echo message) makes `lstat` raise ENAMETOOLONG in the path walk, so every trash move goes to "apply by hand" with "a check failed: OSError: File name too long", which names no settings file or hook (reproduced) | skills/fix-findings/scripts/fix_findings.py:401 | general | BLAKE |
| R18 | [1/3] | 🟡 | `json.loads` accepts `NaN`, `Infinity` and `-Infinity` in ignored fields. An invalid JSON manifest can therefore execute valid moves. Reject nonstandard constants through `parse_constant` and test whole-manifest rejection. | skills/fix-findings/scripts/fix_findings.py:106 | 2 | BOB |
| R19 | [1/3] | 🟡 | `_kind` performs two `lstat` calls for every present path. `trail` also calls `islink`, which hides filesystem errors. Use a single `lstat` helper that returns the file type or absence and propagates other errors. Reuse it for presence and link checks. | skills/fix-findings/scripts/fix_findings.py:316 | 3 | BOB |
| R20 | [1/3] | 🟡 | `build_manifest` retains all duplicate actions until the final JSON serialization pass. Repeated registrations and tombstones multiply memory use. Deduplicate as actions are produced, preserving first occurrence and stable move ordering. | skills/audit-tombstones/scripts/tombstones.py:463 | 7 | BOB |
| R21 | [1/3] | 🟡 | The read-only emitter test uses `_files`, which excludes the journal and empty trash directories. It would miss writes to those paths. Use a complete tree snapshot for this test and reserve the exclusions for undo comparisons. | skills/audit-tombstones/scripts/test_tombstones_manifest.py:269 | 7 | BOB |
| R22 | [1/3] | 🟡 | The end-to-end `_apply` helper discards the return code. Its tests can accept correct output and disk changes despite an erroneous failure exit. Assert that `fix_findings.run` returns zero. | skills/audit-tombstones/scripts/test_tombstones_manifest.py:418 | 7 | BOB |
| R23 | [1/3] | 🟡 | `assert len(source) == 500` checks a literal constructed entirely inside the test. Remove the constant assertion and retain the parsed-value comparison. | skills/fix-findings/scripts/test_fix_findings.py:138 | 2 | BOB |
| R24 | [1/3] | 🟡 | The non-ASCII undo test disables UTF-8 mode and locale coercion. Run `test_non_ascii_config_dir_is_read_as_utf8_in_an_ascii_locale` on Linux with Python 3.9 and an ASCII filesystem encoding. Check whether surrogate-escaped command-line paths trigger `_is_unsafe` before undo. | skills/fix-findings/scripts/test_fix_findings_undo.py:248 | 6 | BOB |
| R25 | [1/3] | ⚪ | `settings_lead_inside` turns every OSError into True, so an unreadable project `.claude` with no settings link reports "a settings file leads into a folder that this tool changes" (reproduced). Stopping is correct per the design, but the printed cause is wrong; also print the error class and strerror (fix_findings.py:593 and :685) | skills/fix-findings/scripts/fix_findings.py:206 | 3 | ALICE |
| R26 | [1/3] | ⚪ | Untested new branches: "cannot read the journal" (fix_findings.py:268-269) and apply's "cannot open the journal" (:601-602) show as missed in a branch coverage run; the check 5 reason for a non-string `file` value, which must not echo the value (:369), has no test either | skills/fix-findings/scripts/fix_findings.py:369 | 5 | ALICE |
| R27 | [1/3] | ⚪ | A command or agent definition whose frontmatter holds only values the parser cannot read (for example only `argument-hint: [pr]`) gets "frontmatter has hooks or is not readable" and blocks every move, although it has no hooks (reproduced) | skills/fix-findings/scripts/fix_findings.py:221 | general | BLAKE |
| R28 | [1/3] | ⚪ | Check-then-act: `os.rename` silently replaces a file that appears at the trash path after `_check_trash` ran (the settings and file searches run in between), and at the source path during undo. The shared convention says never overwrite (`mv -n`), and the journal lock does not stop other audits' shell moves | skills/fix-findings/scripts/fix_findings.py:531 | general | BLAKE |
| R29 | [1/3] | ⚪ | An interrupt or kill between the rename and the journal append leaves the item in the trash with no journal line and no printed line, so `--undo` cannot restore it (only OSError is handled) | skills/fix-findings/scripts/fix_findings.py:537 | general | BLAKE |
| R30 | [1/3] | ⚪ | The CLI adds `--config-dir` and `--project-dir`, which the PRD interface (`--plan`/`--apply`/`--undo`) does not list | skills/fix-findings/scripts/fix_findings.py:706 | general | BLAKE |
| R31 | [1/3] | ⚪ | A register can produce a manifest larger than the consumer's 5 MiB limit. The design review explicitly retained this limitation. The consumer rejects it before moving anything. | skills/audit-tombstones/scripts/tombstones.py:456 | 7 | BOB |

## Decision notes

Kept for rework:

- R1: two reviewers, mechanical.
- R2: reproduced: undo of run 1 took the item of run 2 (breaks PRD decision 5).
- R5: confirmed by reading: the fragment blocks the recovery line that the tool prints.
- R6: confirmed by reading: Blocked carries no line after a successful rename.
- R9: reproduced: --plan with a missing project dir exits 0.
- R10: reproduced: a file of a 0700 hooks folder lands below 0755 trash folders. Scope of the fix: make the folders that the tool creates private; an existing trash folder is left as it is.

High findings that were discarded, each with its reason:

- R3: contradicts the approved design: another program that writes in the config dir during a run is an accepted risk; no tool renames the journal, and a replaced or deleted one is caught by st_nlink.
- R4: contradicts the approved design: the undo state table puts this row first, and the message says that the source is present and the trash holds nothing, so nothing is concealed.
- R7: contradicts the approved design: apply uses the same exclusion set as plan; it matters only when another program recreates a file during the run, an accepted risk.
- R8: contradicts the approved design: an action that was by hand in the plan can run in the apply when it passes every check live; the new journal is empty and names nothing.

Deferred to the batch end:

- R24: one voice, so the gate allows no task; deferred because the finding is supported: an ASCII-decoded config dir is `unsafe` (probed), so the test exits 2 on Linux, the only CI system, and the CI run of the pull request would be red. Not run on Linux.

Every other row has one voice and is medium or low, so it is discarded per the gate rule and stored in the ledger.

R24 was not queued as a check (not queued: command shape): its check needs a Linux host, and a local container run was refused by a guard.

## Alice

Findings: R1, R11, R12, R13, R25, R26.

R1: fail
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
R10: fail
R11: pass
R12: pass
R13: pass

## Blake

Findings: R14, R15, R16, R17, R27, R28, R29, R30.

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

Findings: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R18, R19, R20, R21, R22, R23, R24, R31. Buckets: 16 FIX, 1 VERIFY (R24), 1 KNOWN (R31).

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

Verdict: 31 findings

Tests: 3989 passed, 0 failed, 1 skipped (suite run this cycle)
