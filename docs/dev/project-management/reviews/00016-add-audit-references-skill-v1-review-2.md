---
prd: docs/dev/project-management/prds/wip/00016-add-audit-references-skill-v1.md
review: 2
date: 2026-12-26
head_sha: 4a0836dc1e872766f50f107c41c9a2310a7f08bb
codex_thread_id: 01a2b036-28b4-77d1-9279-f46533ba9385
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 160b31f1
  carl: 8aa9bbef
---

# Review: 00016-add-audit-references-skill-v1

Diff range: `874860a1bbffd19d6f14f699740062d376b34d5a..4a0836dc1e872766f50f107c41c9a2310a7f08bb`

codex_rung_guard: not fired

## Review Summary

Incremental review of the cycle 1 rework (tasks 4 and 5). No critical finding. One high finding (R1), from two reviewers.

- Alice, Blake and Bob (codex, inlined prompt, prior thread passed for resume) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **R1 is real, and the rework introduced it.** The coordinator reproduced it with `docs/dev/tmp/repro_00016_c2.py`: a hook with `command: "bash"` and `args: ["-c", "/bin/echo MARKER && /a/run.sh"]` puts the whole shell text into the finding title. Inline secrets in that text would be printed. The same text in shell form prints only the script path. Alice rated it medium and Bob high; the table keeps the higher one.
- **R2 is real.** `audit-config` does not end within 10 s when `settings.json` is a FIFO; with a FIFO `.mcp.json` it reports the input and ends.
- **Consolidation was corrected model-side.** Bob's VERIFY item asks for the check that proves Alice's R2. The coordinator ran it, so the two are one row. 13 script rows became 12.
- Five Blake findings match calls settled in cycle 1 and are listed under Auto-dismissed.
- Fail-first replay: 109 touched tests ran, 68 fail at the base, 41 pass.
- The disk was almost full in this cycle (between 235 MB and 836 MB free). One scratch write failed and was repeated. No review input was lost.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟠 | The rework lets a whole exec-form shell command become a pointer target. With `command: "bash"` and `args: ["-c", "/opt/a.sh --password=EXAMPLEVALUE ; /opt/b.sh"]`, the report title prints the full string, inline values included (probed). This breaks the rule that `Pointer.target` never holds a raw command. It follows the letter of amendment rule 2, so narrow that rule: keep the whole element only when it has no shell syntax and no ` -` option, else use `_script_parts(word)`, and add a `-c` test. | skills/audit-references/scripts/hook_commands.py:125 | 4 | ALICE, BOB |
| R2 | [2/3] | 🟡 | The new CHANGELOG line (CHANGELOG.md:34) says audit-config reports a pipe or special settings file instead of hanging. This is false for settings files: `_load` still calls `path.read_text` on them before any guarded reader, so a FIFO `settings.json` still hangs audit-config (probed: timeout at 10 s, while audit-references reports it). No audit-config test runs this case. Check `stat.S_ISREG` inside the `_load` try block, raising `OSError` into the existing unreadable path, and add a time-limited audit-config FIFO test. | skills/audit-config/scripts/audit_config.py:32 | 4 | ALICE, BOB |
| R3 | [1/3] | 🟡 | Dependency paths outside the fixed prefixes are silently dropped, not even "could not verify". Broken `templates/missing.md`, `lib/missing.py` and `hooks/missing.py` give 0 pointers and 0 findings (reproduced) | skills/audit-references/scripts/references.py:43 | general | BLAKE |
| R4 | [1/3] | 🟡 | A valid nested command folder (`commands/a/b/x.md`) emits HIGH "audit input unparseable; results incomplete" (reproduced), so the config can never be green. It also sets skills_complete false, which by code turns every dead Skill() permission into "could not verify" | skills/audit-references/scripts/references.py:153 | general | BLAKE |
| R5 | [1/3] | 🟡 | A leading redirection such as `>/tmp/output.sh true` still produces a script pointer through `_script_parts`. Apply amendment 10's leading-redirection exclusion before scanning script suffixes and test a redirection with a script suffix. | skills/audit-references/scripts/hook_commands.py:106 | 4 | BOB |
| R6 | [1/3] | 🟡 | Exec-form findings can cite an earlier argument instead of their command. An `echo` entry with `args: ["node"]` before a `node` entry makes the second entry cite the first argument. Search command values after their corresponding `command` keys and add this regression. | skills/audit-references/scripts/references.py:220 | 4 | BOB |
| R7 | [1/3] | 🟡 | URL removal consumes an adjacent shell command in `curl https://host.invalid/i.sh&&/a/next.sh`. Preserve unquoted shell operator boundaries during URL removal and assert that `/a/next.sh` remains an INFO pointer. | skills/audit-references/scripts/hook_commands.py:87 | 4 | BOB |
| R8 | [1/3] | 🟡 | `_command_targets` and `_exec_targets` duplicate the construction of the filtered target dictionary and launch-word set. Return both from one shared helper while retaining the separate shell and exec argument rules. | skills/audit-references/scripts/hook_commands.py:104 | 4 | BOB |
| R9 | [1/3] | 🟡 | Each Markdown command candidate incurs two `stat` calls through `is_folder` and `is_file`. Read its mode once through the existing error-handling boundary and classify that mode at both supported depths. | skills/audit-references/scripts/references.py:143 | 4 | BOB |
| R10 | [1/3] | 🟡 | The exec-form URL cases pass against the old implementation because it ignores `args` entirely. Include a local script beside the URL and assert the exact surviving pointers as well as marker removal. | skills/audit-references/scripts/test_references_rework.py:254 | 4 | BOB, mech-check |
| R11 | [1/3] | ⚪ | Matchers that name a server but use a tool pattern (`mcp__serena__find.*`, `mcp__serena__(a or b)`) are never checked against the server list. The second is split on the inner pipe character and reported with the fragment target `mcp__serena__(a` (reproduced) | skills/audit-references/scripts/references.py:226 | general | BLAKE |
| R12 | [1/3] | ⚪ | The replay reports 18 passing cases in the existing parametrized extraction test. These preserve earlier behavior and fall outside the changed expectation for the extensionless first program. | skills/audit-references/scripts/test_references.py:128 | 4 | BOB, mech-check |

### Auto-dismissed (ledger)

- [BLAKE] 🟠 One unrelated plugin that declares `skills` or `commands` in plugin.json turns dead `Skill(superpowers:*)` and `Skill(agent-introspection-debugging)` into INFO "could not verify", and the skill then prints "clean" if nothing else is above INFO. This breaks the PRD success metric (reproduced). `ns:*` with an uninstalled `ns` is dangling for certain, but the `:*` is stripped first, so it falls into the bare-name branch | File: skills/audit-references/scripts/references.py:492 — single-voice
- [BLAKE] 🟠 A missing `## Dependencies` path is downgraded to "could not verify: the path may belong to another skill" whenever the same bullet or paragraph holds any other one-word backtick span. "`scripts/missing.py`, run with `python3`" is never reported dangling (reproduced). Tool names, flags and file names all trigger it | File: skills/audit-references/scripts/references.py:331 — single-voice; the approved design sets this rule because the path may belong to another skill
- [BLAKE] 🟠 Any gap in the plugin-side inventory suppresses every absent-server matcher, including plain names like `serena` that a plugin server (always `plugin_*`) can never supply. Reproduced with no installed_plugins.json (no plugins) and with one plugin using `"mcpServers": "./servers.json"`; both give INFO, not dangling. A missing plugin root has the same effect by code. The PRD asks for "could not verify" only on plugin-pointer checks when the manifest is unreadable | File: skills/audit-references/scripts/references.py:674 — single-voice
- [BLAKE] 🟡 MCP names are pooled from every `projects[...]` entry in .claude.json, so a server configured only in an unrelated repo makes a stale global or current-project matcher resolve "ok". Reproduced: `mcp__serena__.*` is silent when only `/elsewhere` defines serena. These are not the live configured servers | File: skills/audit-references/scripts/references.py:617 — single-voice
- [BLAKE] 🟡 A hook command that is compound or uses an unrecognized launcher (`|| true`, `uv run`, `python3 -u`) returns "unverified" before any stat. A literal missing script is never reported dangling, and an existing one is still listed as "could not verify" (both reproduced for `|| true`) | File: skills/audit-references/scripts/references.py:418 — single-voice; the approved design gives unverified for both forms

## Alice

[ALICE] 🟡 The new CHANGELOG line (CHANGELOG.md:34) says audit-config reports a pipe or special settings file instead of hanging. This is false for settings files: `_load` still calls `path.read_text` on them before any guarded reader, so a FIFO `settings.json` still hangs audit-config (probed: timeout at 10 s, while audit-references reports it). No audit-config test runs this case. Check `stat.S_ISREG` inside the `_load` try block, raising `OSError` into the existing unreadable path, and add a time-limited audit-config FIFO test. | File: skills/audit-config/scripts/audit_config.py:32 | Task: 4
[ALICE] 🟡 The rework lets a whole exec-form shell command become a pointer target. With `command: "bash"` and `args: ["-c", "/opt/a.sh --password=EXAMPLEVALUE ; /opt/b.sh"]`, the report title prints the full string, inline values included (probed). This breaks the rule that `Pointer.target` never holds a raw command. It follows the letter of amendment rule 2, so narrow that rule: keep the whole element only when it has no shell syntax and no ` -` option, else use `_script_parts(word)`, and add a `-c` test. | File: skills/audit-references/scripts/hook_commands.py:125 | Task: 4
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

[BLAKE] 🟠 One unrelated plugin that declares `skills` or `commands` in plugin.json turns dead `Skill(superpowers:*)` and `Skill(agent-introspection-debugging)` into INFO "could not verify", and the skill then prints "clean" if nothing else is above INFO. This breaks the PRD success metric (reproduced). `ns:*` with an uninstalled `ns` is dangling for certain, but the `:*` is stripped first, so it falls into the bare-name branch | File: skills/audit-references/scripts/references.py:492 | Task: general
[BLAKE] 🟠 A missing `## Dependencies` path is downgraded to "could not verify: the path may belong to another skill" whenever the same bullet or paragraph holds any other one-word backtick span. "`scripts/missing.py`, run with `python3`" is never reported dangling (reproduced). Tool names, flags and file names all trigger it | File: skills/audit-references/scripts/references.py:331 | Task: general
[BLAKE] 🟠 Any gap in the plugin-side inventory suppresses every absent-server matcher, including plain names like `serena` that a plugin server (always `plugin_*`) can never supply. Reproduced with no installed_plugins.json (no plugins) and with one plugin using `"mcpServers": "./servers.json"`; both give INFO, not dangling. A missing plugin root has the same effect by code. The PRD asks for "could not verify" only on plugin-pointer checks when the manifest is unreadable | File: skills/audit-references/scripts/references.py:674 | Task: general
[BLAKE] 🟡 MCP names are pooled from every `projects[...]` entry in .claude.json, so a server configured only in an unrelated repo makes a stale global or current-project matcher resolve "ok". Reproduced: `mcp__serena__.*` is silent when only `/elsewhere` defines serena. These are not the live configured servers | File: skills/audit-references/scripts/references.py:617 | Task: general
[BLAKE] 🟡 A hook command that is compound or uses an unrecognized launcher (`|| true`, `uv run`, `python3 -u`) returns "unverified" before any stat. A literal missing script is never reported dangling, and an existing one is still listed as "could not verify" (both reproduced for `|| true`) | File: skills/audit-references/scripts/references.py:418 | Task: general
[BLAKE] 🟡 Dependency paths outside the fixed prefixes are silently dropped, not even "could not verify". Broken `templates/missing.md`, `lib/missing.py` and `hooks/missing.py` give 0 pointers and 0 findings (reproduced) | File: skills/audit-references/scripts/references.py:43 | Task: general
[BLAKE] 🟡 A valid nested command folder (`commands/a/b/x.md`) emits HIGH "audit input unparseable; results incomplete" (reproduced), so the config can never be green. It also sets skills_complete false, which by code turns every dead Skill() permission into "could not verify" | File: skills/audit-references/scripts/references.py:153 | Task: general
[BLAKE] ⚪ Matchers that name a server but use a tool pattern (`mcp__serena__find.*`, `mcp__serena__(a|b)`) are never checked against the server list. The second is split on the inner `|` and reported with the fragment target `mcp__serena__(a` (reproduced) | File: skills/audit-references/scripts/references.py:226 | Task: general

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

FIX:
[BOB] 🟠 Exec-form `bash` with arguments `["-c", "/bin/echo MARKER && /a/run.sh"]` puts the entire shell fragment into the finding title. Extract only script parts from shell command arguments and add a regression asserting that `MARKER` never reaches the report. | File: skills/audit-references/scripts/hook_commands.py:125 | Task: 4
[BOB] 🟡 A leading redirection such as `>/tmp/output.sh true` still produces a script pointer through `_script_parts`. Apply amendment 10's leading-redirection exclusion before scanning script suffixes and test a redirection with a script suffix. | File: skills/audit-references/scripts/hook_commands.py:106 | Task: 4
[BOB] 🟡 Exec-form findings can cite an earlier argument instead of their command. An `echo` entry with `args: ["node"]` before a `node` entry makes the second entry cite the first argument. Search command values after their corresponding `command` keys and add this regression. | File: skills/audit-references/scripts/references.py:220 | Task: 4
[BOB] 🟡 URL removal consumes an adjacent shell command in `curl https://host.invalid/i.sh&&/a/next.sh`. Preserve unquoted shell operator boundaries during URL removal and assert that `/a/next.sh` remains an INFO pointer. | File: skills/audit-references/scripts/hook_commands.py:87 | Task: 4
[BOB] 🟡 `_command_targets` and `_exec_targets` duplicate the construction of the filtered target dictionary and launch-word set. Return both from one shared helper while retaining the separate shell and exec argument rules. | File: skills/audit-references/scripts/hook_commands.py:104 | Task: 4
[BOB] 🟡 Each Markdown command candidate incurs two `stat` calls through `is_folder` and `is_file`. Read its mode once through the existing error-handling boundary and classify that mode at both supported depths. | File: skills/audit-references/scripts/references.py:143 | Task: 4
[BOB] 🟡 The exec-form URL cases pass against the old implementation because it ignores `args` entirely. Include a local script beside the URL and assert the exact surviving pointers as well as marker removal. | File: skills/audit-references/scripts/test_references_rework.py:254 | Task: 4

VERIFY:
[BOB] ⚪ Check the new `audit-config` changelog claim directly. Run its CLI in a temporary home with a FIFO replacing `settings.json`, then `.mcp.json`, under a timeout. Require an input finding and normal termination in each case. The new subprocess tests exercise only `audit-references`. | File: CHANGELOG.md:34 | Task: 4

KNOWN:
[BOB] ⚪ The replay reports 18 passing cases in the existing parametrized extraction test. These preserve earlier behavior and fall outside the changed expectation for the extensionless first program. | File: skills/audit-references/scripts/test_references.py:128 | Task: 4

R1: fail
R2: fail
R3: pass
R4: pass
R6: pass
R7: fail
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

No queue file. Bob's one check was run in this cycle: the settings.json case failed (R2) and the .mcp.json case passed.

Verdict: 12 findings
Tests: 2450 passed, 0 failed, 0 skipped (reused from last-verification.json at 161d568)
