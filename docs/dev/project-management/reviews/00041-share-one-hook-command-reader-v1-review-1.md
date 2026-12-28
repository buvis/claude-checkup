---
prd: docs/dev/project-management/prds/wip/00041-share-one-hook-command-reader-v1.md
review: 1
date: 2026-12-28
head_sha: 910f9f7f7a53bcbe93651d5d5f09dd0030688590
codex_thread_id: 01a2bc9d-82f9-7a82-b401-023d013f6d1f
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 21abb720
  carl: a9477178
---

# Review: 00041-share-one-hook-command-reader-v1

Diff range: `830876204f14a9f71a32de4dbaeceea75d093e8f..910f9f7f7a53bcbe93651d5d5f09dd0030688590`

codex_rung_guard: not fired

## Review Summary

Reviewed: 6 completed tasks (full review)
PRDs checked: 00041-share-one-hook-command-reader-v1

### Agent Status

- Alice: available
- Blake: available
- Bob: available (codex, inlined prompt)
- Carl: unavailable. The copilot backend exited 1 twice (first run and the one retry, dispatch 076d6e58): `Model "gemini-3.8-flash" is not available.` The diff holds no UI code.

Context pack: ok.

Consolidation: script, then corrected on the model side. The script gave 28 rows. Rows that name one defect in the same place in different words are merged here (R3, R5 to R8), the two mechanical rows are joined to R7, R19 and R20, and Refs are numbered again. Where two reviewers gave different severities, the higher one stands. The orchestrator reproduced R2, R3, R5, R6, R9, R10, R11 and R15 with a probe at HEAD.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/3] | 🟡 | Exec form `{"command":"bash","args":["-c","$HOME/.claude/hooks/x.sh"]}` gets the `NO_SHELL` reason, so the config audit neither checks nor scans the script, although the `-c` shell does expand `$HOME` and `~` (reproduced). The shell form of the same hook is scanned. Do not apply the `NO_SHELL` override to parts that come from a `-c` command string | lib/hook_commands.py:164 | 2 | ALICE, BLAKE, BOB |
| R2 | [2/3] | 🟠 | A quoted script path that holds a space is lost when the command also has a redirect, `&&` or an or-list, or stands behind an unknown launcher. `bash "/tmp/My Scripts/a.sh" > /dev/null` and `uv run "/tmp/My Scripts/a.py"` yield only the relative fragment `Scripts/a.sh`, so the config audit neither scans the script nor gives the INFO that the PRD requires, and the references audit prints the fragment. Keep a complete shell word that is a path whole and mark it unsure | lib/hook_commands.py:113 | 2 | BLAKE, BOB |
| R3 | [2/3] | 🟠 | An exec-form `bash -c` or `sh -c` string is searched for scripts only when the whole string ends in a script suffix. `["-c","/opt/risky.sh --quiet"]` misses the script and `["-c","/x/ghost.sh; echo done"]` does not report the missing one; the shell form finds both. When the argument is a command string, run `_script_parts` on it whatever its ending, and add a regression test with a risky script | lib/hook_commands.py:156 | 2 | ALICE, BOB |
| R4 | [2/3] | 🟡 | A working hook that starts a directory or an extensionless module is reported as `CRITICAL hook script not found`, with advice to remove it: `python3 /dir` (has `__main__.py`), `node /dir` (has `index.js`), `bash /dev/stdin`. The references audit says the same path is ok. Apply "not a regular file is missing" only to targets with a script suffix, and otherwise require that the path is absent | skills/audit-config/scripts/checks_hooks.py:128 | 5 | ALICE, BLAKE |
| R5 | [2/3] | 🟠 | Part of a web address is reported as a missing file, against "A web address is never reported as a missing file": `curl "https://example.com/a;/ghost.sh"` leaves `/ghost.sh` in both forms, and `bash "https://example.com/dl(1)/i.sh"` leaves `/i.sh`. The URL pattern stops at `;` and `(`. Remove a complete URL word before the word is split at shell syntax, and test both forms | lib/hook_commands.py:26 | 2 | BLAKE, BOB |
| R6 | [2/3] | 🟡 | A hook entry that is not an object, or whose `command` is not a text (`"command": null`, `"command": 5`), stops the whole config audit with an exception. Python 3.9 `shlex.split(None)` also reads stdin. Skip such an entry, and test that a later valid hook still gets its findings | skills/audit-config/scripts/checks_hooks.py:45 | 5 | BLAKE, BOB |
| R7 | [2/3] | 🟡 | `test_slow_pre_tool_use_hook_is_reported_in_both_forms` passes against the pre-change code and cannot tell whether the slow-operation check reads the joined text; a mutant that reads only the first word passes all tests. Add a case with the slow token only in `args`, such as `bash` with `["-c","sleep 5"]` | skills/audit-config/scripts/test_hook_forms.py:194 | 5 | ALICE, BOB, mech-check |
| R8 | [2/3] | 🟡 | An existing script under a folder whose name holds ` -` (`OneDrive - Acme`) is reported as INFO not found at the cut path, and its body is not scanned. The design accepts this ambiguity so that no argument is printed | lib/hook_commands.py:96 | 2 | ALICE, BOB |
| R9 | [1/3] | 🟠 | The compound-command fallback splits the original program word before the cut. `"/opt/a.sh --token=SECRET.sh" && true` gives an additional target `SECRET.sh`, which the references audit prints. Exclude the raw program word from the fallback scan after its cut target is taken | lib/hook_commands.py:132 | 2 | BOB |
| R10 | [1/3] | 🟠 | Single-quote detection matches text across unrelated arguments. `bash "$HOME/hooks/a.sh" '$HOME'` marks the expanded script `UNEXPANDED`, so its body is not scanned. Tie the quote information to the word that it belongs to and test mixed quoting | lib/hook_commands.py:92 | 2 | BOB |
| R11 | [1/3] | 🟠 | The suggested `chmod +x` command holds the script path without shell quoting. Paths with a space are now supported and give wrong advice, and a shell separator in a path can add a command. Use `shlex.quote(str(script))` and assert the complete fix text | skills/audit-config/scripts/checks_hooks.py:147 | 5 | BOB |
| R12 | [1/3] | 🟡 | No test covers the new `run` wiring: with the `.absolute()` line removed and `project_dir` no longer passed to `check_hooks`, all audit-config tests still pass | skills/audit-config/scripts/audit_config.py:93 | 5 | ALICE |
| R13 | [1/3] | 🟡 | No test covers "a candidate that is not a regular file does not end the lookup"; a mutant that stops at the first such candidate passes all tests | skills/audit-config/scripts/checks_hooks.py:126 | 5 | ALICE |
| R14 | [1/3] | 🟡 | `references.py` still defines `_VARIABLE`, identical to the new one in `lib/hook_commands.py`, and a near copy of `_UNCHECKABLE` | skills/audit-references/scripts/references.py:361 | 4 | ALICE |
| R15 | [1/3] | 🟡 | `own_dir` uses a substring test, so a literal `~/.claude/hooks/CLAUDE_CONFIG_DIR_backup.sh` loses its config fallback | lib/hook_commands.py:182 | 3 | BOB |
| R16 | [1/3] | 🟡 | The exec-form parity table has no case for a SessionStart script body that downloads and runs code; its scripts hold HTTP POSTs | skills/audit-config/scripts/test_hook_forms.py:176 | 5 | BOB |
| R17 | [1/3] | 🟡 | Both readers repeat the construction of the target dictionary and of the raw launch-word set | lib/hook_commands.py:130 | 2 | BOB |
| R18 | [1/3] | 🟡 | The unknown-variable test repeats the same project-directory assertions for every unrelated parameter | lib/tests/test_hook_commands.py:390 | 3 | BOB |
| R19 | [1/3] | 🟡 | `test_started_binary_is_not_read_as_text` passes against the pre-change code; the PRD asks for this guard | skills/audit-config/scripts/test_hook_forms.py:275 | 5 | BOB, mech-check |
| R20 | [1/3] | 🟡 | 10 touched cases pass against the pre-change code; they protect fallback, exclusion and dependency behavior that the PRD keeps | skills/audit-references/scripts/test_references_real_home.py:31 | 4 | BOB, mech-check |
| R21 | [1/3] | 🟡 | Secrets inside a script name or behind an unsupported suffix can still be printed; the PRD gives this to PRD 00042 | lib/hook_commands.py:32 | general | BOB |
| R22 | [1/3] | ⚪ | The new fallback reason "the path cannot be checked" has no test | skills/audit-references/scripts/references.py:422 | 4 | ALICE |
| R23 | [1/3] | ⚪ | `curl` piped to `shasum` in a SessionStart command gives HIGH "downloads and executes a script", because the pattern has no word end behind `sh`; the pattern is old, but inline commands are newly read with it | skills/audit-config/scripts/checks_hooks.py:20 | 5 | ALICE |
| R24 | [1/3] | ⚪ | An exec-form path with `~` inside it (`com~apple~CloudDocs`) is marked `NO_SHELL`, so a missing script there gives no finding | lib/hook_commands.py:27 | 2 | ALICE |

## Alice

Eleven findings: R1, R3, R4, R7, R8, R12, R13, R14, R22, R23, R24. Alice ran four mutants on scratch copies.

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

## Blake

Five findings: R1, R2, R4, R5, R6.

B1: fail. All other B rules: pass.

## Bob

Seventeen findings. FIX: R2, R3, R5, R6, R7, R9, R10, R11, R15, R16, R17, R18. VERIFY: none. KNOWN: R1, R8, R19, R20, R21.

R1: fail
R2: fail
R3: pass
R4: pass
R6: pass
R7: fail
R8: fail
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

- Tautological shapes: none in 122 test functions.
- Fail-first replay: 39 touched tests ran, 27 failed against the base, 12 passed (R7, R19, R20); 2 test files could not be collected at the base, so their tests fail there.

The gate command prints no `PASS/FAIL/SKIP/EXIT` line, so `review-stage` recorded no counts. The count below comes from the pytest summary in this cycle's gate log (`dev/bin/release-checks`, exit 0).

Verdict: 24 findings
Tests: 3949 passed (suite run this cycle)
