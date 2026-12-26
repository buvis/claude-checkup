---
prd: docs/dev/project-management/prds/wip/00015-add-audit-tombstones-skill-v1.md
review: 2
date: 2026-12-26
head_sha: 9b347e4038e983db0a5568aff19a3b06c0a28b45
codex_thread_id: 01a2afcc-1a0a-7020-994f-218409f44b16
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: fdb3977d
  carl: 4de199d7
---

# Review: 00015-add-audit-tombstones-skill-v1

Diff range: `66f1ba96a343c753bbfeb754762e2b7a99bbd4a0..9b347e4038e983db0a5568aff19a3b06c0a28b45`

codex_rung_guard: not fired

## Review Summary

Incremental review of the cycle 1 rework (task 3). No critical finding. One high finding (R1), from one reviewer.

- Alice, Blake and Bob (codex, inlined prompt, prior thread passed for resume) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- No reviewer reports a cycle 1 high finding as open. The coordinator ran the cycle 1 reproduction again: all five cases give HIGH.
- **R1 is real.** The coordinator reproduced it with `docs/dev/tmp/repro_00015_c2.py`: a path glued to a short option (`-f"/gone/pidash"`) inside a nested command with an operator prints green. The output is the same at the pre-rework commit `66f1ba9`, so the rework did not introduce it. The same glued form at the top level of a command also prints green, at both commits.
- `review-stage` skipped the fail-first replay because its `python3` has no pytest. The coordinator ran it by hand with `uv`: 42 touched tests, 34 fail at the base, 8 pass. The result was put in the context file before dispatch, and `mech-check` is added to R2, R7, R14 and R15.
- A live `audit-claude-config` run was not done.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [1/3] | 🟠 | `_word_candidates` still drops split pieces when a nested parse contains an operator. For `bash -c 'grep -f"/gone/pidash" input; true'`, the nested parser produces `-f/gone/pidash` and loses the required `/gone/pidash` candidate. The audit can report green for this dangling reference. Always include `_PIECE_SPLIT.split(word)` as required by amended step 2. Add a regression test with and without `; true`. | skills/audit-tombstones/scripts/tombstones.py:233 | 3 | BOB |
| R2 | [1/3] | 🟡 | `test_empty_command_has_no_non_empty_candidate` passes against the pre-change code and cannot fail in practice: an empty command yields no shell words, so `_word_candidates` and its `- {""}` filter never run, and `not any({""})` is also True. Delete it | skills/audit-tombstones/scripts/test_tombstones_contract.py:64 | 3 | ALICE, mech-check |
| R3 | [1/3] | 🟡 | The unreadable-alias test accepts either settings filename through the shared `settings` prefix. It cannot detect attribution to the missing alias. Parameterize the expected filename and assert the complete reported path for each case. | skills/audit-tombstones/scripts/test_tombstones_contract.py:168 | 3 | BOB |
| R4 | [1/3] | 🟡 | The new exec-form distinction lacks coverage for malformed arguments. Test `args: [5]` with a literal executable containing spaces and require HIGH plus INFO. Test a non-list `args` with the same executable and require shell parsing plus INFO. | skills/audit-tombstones/scripts/tombstones.py:179 | 3 | BOB |
| R5 | [1/3] | 🟡 | The `/g*/Dropbox (Personal)/pidash.py` fixture scans the host root and matching host directories. An unrelated inaccessible directory can add INFO findings. Construct the wildcard and candidate paths beneath `env.hooks` to isolate the test. | skills/audit-tombstones/scripts/test_tombstones_contract.py:26 | 3 | BOB |
| R6 | [1/3] | 🟡 | `_resolved_registrations` constructs the command-and-arguments tuple twice. Bind `texts = (command, *(args or ()))` once and reuse it for length checking and exec-form candidate generation. Keep `args is None` as the shell-form discriminator. | skills/audit-tombstones/scripts/tombstones.py:322 | 3 | BOB |
| R7 | [1/3] | 🟡 | [MECH] The new nested-exec parsing case passes against the old implementation. Use a nested quoted path containing parentheses so the case exercises both nested parsing and the repaired whole-word retention. | skills/audit-tombstones/scripts/test_tombstones_contract.py:101 | 3 | BOB, mech-check |
| R8 | [1/3] | ⚪ | Residual of the settings-dedupe finding: a first name that fails with an error other than FileNotFoundError still uses up the realpath. With `settings.json` linked to `<regular file>/../settings.local.json` (ENOTDIR), the readable `settings.local.json` and its live registration are never read (reproduced). The report still shows a "cannot read settings.json" INFO, so it is not green, and this matches contract item 4. If fixed, mark a target as read only after a successful read and dedupe the INFO by target | skills/audit-tombstones/scripts/tombstones.py:200 | 3 | ALICE |
| R9 | [1/3] | ⚪ | The design risk line still says a quoted word "with spaces and no operator" is read both ways. After the rework, a quoted word with an operator is too: `bash -c "/hooks/x.sh --exclude pidash --out /tmp/a; true"` is now flagged for `/hooks/*pidash*` (reproduced). SKILL.md is already correct, so drop "and no operator" | docs/dev/project-management/designs/00015-add-audit-tombstones-skill-v1-design.md:200 | 3 | ALICE |
| R10 | [1/3] | ⚪ | A live hook such as `bash -c "/hooks/live.sh --exclude pidash"` is reported HIGH "still registered" for `/hooks/*pidash*`, because the whole quoted command string is also matched as one path (reproduced). The how-to-proceed block then says to remove the registration. SKILL.md documents the doubtful survivor, but the report does not mark it as doubtful. | skills/audit-tombstones/scripts/tombstones.py:235 | general | BLAKE |
| R11 | [1/3] | ⚪ | On disk, `*` and `?` skip dot-files, so `dir/*pidash-state*` is green while `dir/.pidash-state` exists (reproduced). Settings matching uses fnmatchcase with no hidden-file rule, so the two checks disagree. SKILL.md does not mention this. | skills/audit-tombstones/scripts/tombstones.py:272 | general | BLAKE |
| R12 | [1/3] | ⚪ | A dangling registration written as `cd <dir> && python3 gone-pidash.py` is not reported against a path pattern (reproduced), although the spec calls dangling registrations the worst survivor. SKILL.md lists relative hook commands as not scanned, and the report itself does not say so. | skills/audit-tombstones/scripts/tombstones.py:246 | general | BLAKE |
| R13 | [1/3] | ⚪ | Cannot statically verify the separate five-case reproduction required by task 3. Run `python3 docs/dev/tmp/repro_00015_c1.py` and confirm all five cases produce HIGH findings. | N/A | 3 | BOB |
| R14 | [1/3] | ⚪ | [MECH] Three unchanged candidate parameters pass against the base. They preserve existing behavior. The amended quoted-operator parameter fails against the base as intended. | skills/audit-tombstones/scripts/test_tombstones.py:462 | 3 | BOB, mech-check |
| R15 | [1/3] | ⚪ | [MECH] Four remaining base-passing cases preserve empty-command handling, disk wildcard behavior, shell-form splitting and direct-alias deduplication. These controls protect behavior the amended contract explicitly retains. | skills/audit-tombstones/scripts/test_tombstones_contract.py:64 | 3 | BOB, mech-check |
| R16 | [1/3] | ⚪ | Dispatch IDs `28cc83cb` and `c3874bbb` each have two completion records with different durations. These are generated orchestration records. Correcting their producer is outside the tombstones skill rework. | docs/dev/project-management/autopilot/dispatch-metrics.jsonl:834 | general | BOB |

### Auto-dismissed (ledger)

- [BLAKE] 🟡 Settings survivors are not identified. Each HIGH line shows only the event and the register pattern, so two different dead hooks print byte-identical lines (reproduced, and the six-hook pidash test expects six identical lines). The user cannot tell which registrations to remove. Print the matched path or the hook's position, not the whole command. | File: skills/audit-tombstones/scripts/tombstones.py:353 — single-voice
- [BLAKE] 🟡 False green on relative artifacts. `hooks/x.py` is rejected as relative, but `./pidash.py` and `hooks/` pass because normpath removes the slash before the check. They become bare names that check no files. Both printed "green, 1 tracked, no survivors" with the target present on disk and no malformed finding. | File: skills/audit-tombstones/scripts/tombstones.py:89 — single-voice
- [BLAKE] ⚪ An entry whose artifacts are all bare names checks nothing on disk, yet prints "green" while the named file exists (reproduced). SKILL.md only advises adding a path pattern. The script neither enforces it nor says the disk was not checked. | File: skills/audit-tombstones/scripts/tombstones.py:358 — single-voice
- [BLAKE] ⚪ `--config-dir` and `--project-dir` are flags beyond the PRD, which names only `--register`. | File: skills/audit-tombstones/scripts/tombstones.py:410 — single-voice; both flags are in the approved design contract

## Alice

[ALICE] 🟡 `test_empty_command_has_no_non_empty_candidate` passes against the pre-change code and cannot fail in practice: an empty command yields no shell words, so `_word_candidates` and its `- {""}` filter never run, and `not any({""})` is also True. Delete it | File: skills/audit-tombstones/scripts/test_tombstones_contract.py:64 | Task: 3
[ALICE] ⚪ Residual of the settings-dedupe finding: a first name that fails with an error other than FileNotFoundError still uses up the realpath. With `settings.json` linked to `<regular file>/../settings.local.json` (ENOTDIR), the readable `settings.local.json` and its live registration are never read (reproduced). The report still shows a "cannot read settings.json" INFO, so it is not green, and this matches contract item 4. If fixed, mark a target as read only after a successful read and dedupe the INFO by target | File: skills/audit-tombstones/scripts/tombstones.py:200 | Task: 3
[ALICE] ⚪ The design risk line still says a quoted word "with spaces and no operator" is read both ways. After the rework, a quoted word with an operator is too: `bash -c "/hooks/x.sh --exclude pidash --out /tmp/a; true"` is now flagged for `/hooks/*pidash*` (reproduced). SKILL.md is already correct, so drop "and no operator" | File: docs/dev/project-management/designs/00015-add-audit-tombstones-skill-v1-design.md:200 | Task: 3
R1: pass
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

[BLAKE] 🟡 Settings survivors are not identified. Each HIGH line shows only the event and the register pattern, so two different dead hooks print byte-identical lines (reproduced, and the six-hook pidash test expects six identical lines). The user cannot tell which registrations to remove. Print the matched path or the hook's position, not the whole command. | File: skills/audit-tombstones/scripts/tombstones.py:353 | Task: general
[BLAKE] 🟡 False green on relative artifacts. `hooks/x.py` is rejected as relative, but `./pidash.py` and `hooks/` pass because normpath removes the slash before the check. They become bare names that check no files. Both printed "green, 1 tracked, no survivors" with the target present on disk and no malformed finding. | File: skills/audit-tombstones/scripts/tombstones.py:89 | Task: general
[BLAKE] ⚪ An entry whose artifacts are all bare names checks nothing on disk, yet prints "green" while the named file exists (reproduced). SKILL.md only advises adding a path pattern. The script neither enforces it nor says the disk was not checked. | File: skills/audit-tombstones/scripts/tombstones.py:358 | Task: general
[BLAKE] ⚪ A live hook such as `bash -c "/hooks/live.sh --exclude pidash"` is reported HIGH "still registered" for `/hooks/*pidash*`, because the whole quoted command string is also matched as one path (reproduced). The how-to-proceed block then says to remove the registration. SKILL.md documents the doubtful survivor, but the report does not mark it as doubtful. | File: skills/audit-tombstones/scripts/tombstones.py:235 | Task: general
[BLAKE] ⚪ On disk, `*` and `?` skip dot-files, so `dir/*pidash-state*` is green while `dir/.pidash-state` exists (reproduced). Settings matching uses fnmatchcase with no hidden-file rule, so the two checks disagree. SKILL.md does not mention this. | File: skills/audit-tombstones/scripts/tombstones.py:272 | Task: general
[BLAKE] ⚪ A dangling registration written as `cd <dir> && python3 gone-pidash.py` is not reported against a path pattern (reproduced), although the spec calls dangling registrations the worst survivor. SKILL.md lists relative hook commands as not scanned, and the report itself does not say so. | File: skills/audit-tombstones/scripts/tombstones.py:246 | Task: general
[BLAKE] ⚪ `--config-dir` and `--project-dir` are flags beyond the PRD, which names only `--register`. | File: skills/audit-tombstones/scripts/tombstones.py:410 | Task: general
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

FIX:
- [BOB] 🟠 `_word_candidates` still drops split pieces when a nested parse contains an operator. For `bash -c 'grep -f"/gone/pidash" input; true'`, the nested parser produces `-f/gone/pidash` and loses the required `/gone/pidash` candidate. The audit can report green for this dangling reference. Always include `_PIECE_SPLIT.split(word)` as required by amended step 2. Add a regression test with and without `; true`. | File: skills/audit-tombstones/scripts/tombstones.py:233 | Task: 3
- [BOB] 🟡 The unreadable-alias test accepts either settings filename through the shared `settings` prefix. It cannot detect attribution to the missing alias. Parameterize the expected filename and assert the complete reported path for each case. | File: skills/audit-tombstones/scripts/test_tombstones_contract.py:168 | Task: 3
- [BOB] 🟡 The new exec-form distinction lacks coverage for malformed arguments. Test `args: [5]` with a literal executable containing spaces and require HIGH plus INFO. Test a non-list `args` with the same executable and require shell parsing plus INFO. | File: skills/audit-tombstones/scripts/tombstones.py:179 | Task: 3
- [BOB] 🟡 The `/g*/Dropbox (Personal)/pidash.py` fixture scans the host root and matching host directories. An unrelated inaccessible directory can add INFO findings. Construct the wildcard and candidate paths beneath `env.hooks` to isolate the test. | File: skills/audit-tombstones/scripts/test_tombstones_contract.py:26 | Task: 3
- [BOB] 🟡 `_resolved_registrations` constructs the command-and-arguments tuple twice. Bind `texts = (command, *(args or ()))` once and reuse it for length checking and exec-form candidate generation. Keep `args is None` as the shell-form discriminator. | File: skills/audit-tombstones/scripts/tombstones.py:322 | Task: 3
- [BOB] 🟡 [MECH] The new nested-exec parsing case passes against the old implementation. Use a nested quoted path containing parentheses so the case exercises both nested parsing and the repaired whole-word retention. | File: skills/audit-tombstones/scripts/test_tombstones_contract.py:101 | Task: 3

VERIFY:
- [BOB] ⚪ Cannot statically verify the separate five-case reproduction required by task 3. Run `python3 docs/dev/tmp/repro_00015_c1.py` and confirm all five cases produce HIGH findings. | File: N/A | Task: 3

KNOWN:
- [BOB] ⚪ [MECH] Three unchanged candidate parameters pass against the base. They preserve existing behavior. The amended quoted-operator parameter fails against the base as intended. | File: skills/audit-tombstones/scripts/test_tombstones.py:462 | Task: 3
- [BOB] ⚪ [MECH] Four remaining base-passing cases preserve empty-command handling, disk wildcard behavior, shell-form splitting and direct-alias deduplication. These controls protect behavior the amended contract explicitly retains. | File: skills/audit-tombstones/scripts/test_tombstones_contract.py:64 | Task: 3
- [BOB] ⚪ Dispatch IDs `28cc83cb` and `c3874bbb` each have two completion records with different durations. These are generated orchestration records. Correcting their producer is outside the tombstones skill rework. | File: docs/dev/project-management/autopilot/dispatch-metrics.jsonl:834 | Task: general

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

## Verification-check queue

No queue file. Bob's one runnable check was run in this cycle and passed (R13).

Verdict: 16 findings
Tests: 2108 passed, 0 failed, 0 skipped (reused from last-verification.json at a25a5fd)
