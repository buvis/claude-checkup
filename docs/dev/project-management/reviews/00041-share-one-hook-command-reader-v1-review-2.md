---
prd: docs/dev/project-management/prds/wip/00041-share-one-hook-command-reader-v1.md
review: 2
date: 2026-12-28
head_sha: 68ec946fa3932e1c549357ecd658c0d7105c2612
codex_thread_id: 01a2bc9d-82f9-7a82-b401-023d013f6d1f
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: ca0bde7f
  carl: aee3735b
---

# Review: 00041-share-one-hook-command-reader-v1

Diff range: `910f9f7f7a53bcbe93651d5d5f09dd0030688590..68ec946fa3932e1c549357ecd658c0d7105c2612`

codex_rung_guard: not fired

## Review Summary

Reviewed: 3 rework tasks (7, 8, 9), incremental review
PRDs checked: 00041-share-one-hook-command-reader-v1

### Agent Status

- Alice: available
- Blake: available
- Bob: available (codex, inlined prompt, resumed thread)
- Carl: unavailable. The copilot backend exited 1 twice (first run and the one retry, dispatch 409cb237): `Model "gemini-3.8-flash" is not available.` The diff holds no UI code.

Context pack: ok.

Consolidation: script, then corrected on the model side. The script joined three different defects of `lib/hook_commands.py` in one row (now R1, R2 and R11) and split two defects over two rows each (now R7 and R8). The mechanical rows are joined to R15, R16 and R17. Where reviewers gave different severities, the higher one stands. Refs are numbered again.

The orchestrator compared the reader before the PRD, at the cycle 1 head and at HEAD with a probe. R1, R2, R3, R4, R5, R6, R7, R10 and R11 are reproduced. R1, R2, R3, R4 and R6 gave a different, better result before the rework. R5, R10 and R11 are the same as before it, and R7 is older than the PRD.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [1/3] | 🟠 | Rework regression: quoted command text that holds an option before its script keeps only the program. `eval "/usr/bin/nice -n 10 /x/risky.sh"` yields `/usr/bin/nice`, so the risky script is not scanned and a missing one is not reported; the pre-PRD reader and 910f9f7 gave `/x/risky.sh`. `ssh host "/usr/bin/python3 -u /srv/x.py"` and exec `bash -c` with an inner `eval` fail the same way. Look for a second path in the text behind the cut, not only in `head`, and add a case with an option before the script | lib/hook_commands.py:143 | 7 | ALICE |
| R2 | [1/3] | 🟠 | Rework regression: quoted command text that starts with a path and ends in a relative script is now one target that holds its arguments. `ssh host "/usr/bin/login hunter2 deploy.sh"` makes the config audit print `INFO ... not fully read: /usr/bin/login hunter2 deploy.sh`, where the older readers gave `deploy.sh`. This prints a password and breaks "A target holds no text behind the path"; `"/usr/bin/python3 script.py"` also gives a false missing-file INFO. Split such text when it starts with a program followed by more words, and test both cases while keeping quoted paths with spaces whole | lib/hook_commands.py:144 | 7 | ALICE |
| R3 | [1/3] | 🟠 | The new shell payload parser loses outer expansion. In `bash -c "bash '$HOME/hooks/a.sh'"`, the outer shell expands `$HOME`, but the recursive reader assigns `UNEXPANDED` and skips the script. Preserve the outer quoting context and test against an exec payload where the single quotes really prevent expansion | lib/hook_commands.py:177 | 7 | BOB |
| R4 | [1/3] | 🟠 | `_take_command_string` treats any argument named `bash`, `sh` or `zsh` as a launched shell. `exec_targets("echo", ["bash", "-c", "$HOME/ghost.sh"])` now checks a literal argument as an expanded script. Restrict payload recognition to executable positions and supported wrappers | lib/hook_commands.py:168 | 7 | BOB |
| R5 | [1/3] | 🟠 | The fallback can still print a token after a supported script suffix. `bash "My Hooks/a.sh --token=SECRET.sh" > /dev/null` splits the original word because the cut head contains whitespace. The references audit receives `SECRET.sh`. Apply the cut before splitting a path-like word and test this compound case | lib/hook_commands.py:146 | 7 | BOB |
| R6 | [1/3] | 🟠 | The new whole-word handling exposes excluded memory paths containing spaces. `uv run "/srv/projects/Client Name/memory/a.sh"` retains the full private path because `is_excluded` splits the project name at whitespace. Check the intact path before splitting embedded command text. Add both exclusion modes to the regression test | lib/hook_commands.py:156 | 7 | BOB |
| R7 | [3/3] | 🟠 | `flatten_hooks` still crashes on `{"hooks":{"Stop":[{"hooks":5}]}}` (TypeError) because iteration begins before the nested container is validated, and on a top-level `hooks` that is not an object (AttributeError). The new changelog line says that a malformed hook entry no longer stops the audit. Validate both containers and test that later valid groups still run | skills/audit-config/scripts/checks_hooks.py:46 | 8 | ALICE, BLAKE, BOB |
| R8 | [2/3] | 🟡 | The config audit imports the private `_SCRIPT_SUFFIXES` of the shared reader. Give the constant a public name and update both users | skills/audit-config/scripts/checks_hooks.py:17 | 8 | ALICE, BOB |
| R9 | [1/3] | 🟡 | The new option-name stripping has no test: with `word = _OPTION_NAME.sub("", word)` removed, all 774 related tests pass, although `--config="/x/My Dir/a.py"` then loses its folder. Add that case | lib/hook_commands.py:140 | 7 | ALICE |
| R10 | [1/3] | 🟡 | Single-quote tracking applies only to plain launched words. `bash '$HOME/ghost.sh' > /dev/null` and `uv run '$HOME/ghost.py'` still expand literal variables and produce false missing-file findings. Carry the per-word quote information through fallback extraction | lib/hook_commands.py:188 | 7 | BOB |
| R11 | [1/3] | 🟡 | `_take_command_string` does not consume the value of `--rcfile`. `exec_targets("bash", ["--rcfile", "/tmp/rc", "-c", "/opt/risky.sh --quiet"])` misses the script. Handle shell options with separate values and add a regression case | lib/hook_commands.py:172 | 7 | BOB |
| R12 | [1/3] | 🟡 | `_check_target` repeats filesystem lookups with `exists()` after the guarded `stat()` loop, outside the error handler. Record whether the first pass found an existing non-file without a script suffix and use that flag after the loop | skills/audit-config/scripts/checks_hooks.py:140 | 8 | BOB |
| R13 | [1/3] | 🟡 | `exec_targets` constructs artificial launch records with empty targets solely to skip arguments. Pass the skipped indices separately to `_word_targets` | lib/hook_commands.py:201 | 7 | BOB |
| R14 | [1/3] | 🟡 | The rework changes the first changelog entry that task 6 requires verbatim. Restore the prescribed entry and put the `bash -c` correction in the additional rework entry | CHANGELOG.md:40 | 6 | BOB |
| R15 | [1/3] | 🟡 | 38 touched reader cases pass against the pre-change code; they are controls for existing behavior beside cases that fail there | lib/tests/test_hook_commands_words.py:121 | 7 | BOB, mech-check |
| R16 | [1/3] | 🟡 | 8 touched edge cases pass against the pre-change code; they keep the treatment of folders with a script suffix and of ordinary paths | skills/audit-config/scripts/test_hook_edge_cases.py:70 | 8 | BOB, mech-check |
| R17 | [1/3] | 🟡 | The slow-operation test passes against the pre-change code, which already read the joined text. The added `sleep` case now finds a removal of the argument scan, which resolves R7 of cycle 1 | skills/audit-config/scripts/test_hook_forms.py:230 | 9 | BOB, mech-check |

### Auto-dismissed (ledger)

- BLAKE 🟡 Exec form treats a `~` anywhere in a path as an unexpanded home, so a script under `com~apple~CloudDocs` gets no finding. File: lib/hook_commands.py:205. Settled in cycle 1: single-voice.
- BLAKE ⚪ The cut at whitespace before `-` also cuts real folder names (`OneDrive - Acme`). File: lib/hook_commands.py:49. Settled in cycle 1: approved design contract.

## Alice

Five findings: R1, R2, R7, R8, R9.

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

## Blake

Three findings: R7 and the two auto-dismissed ones.

B1: fail. All other B rules: pass.

## Bob

Fourteen findings. FIX: R3, R4, R5, R6, R7, R8, R10, R11, R12, R13, R14. VERIFY: none. KNOWN: R15, R16, R17.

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

## Mechanical checks

- Tautological shapes: none in 44 test functions.
- Fail-first replay: 259 touched tests ran, 212 failed against the base, 47 passed (R15, R16, R17).

The gate command prints no `PASS/FAIL/SKIP/EXIT` line, so `review-stage` recorded no counts. The count below comes from the pytest summary in this cycle's gate log (`dev/bin/release-checks`, exit 0).

Verdict: 17 findings
Tests: 4206 passed (suite run this cycle)
