---
prd: docs/dev/project-management/prds/wip/00012-add-audit-frictions-skill-v1.md
review: 1
date: 2026-12-25
head_sha: 7b658b99760e6bf0f58b8814c533e260cb52c10a
codex_thread_id: 01a2af3d-6a10-7e41-bc62-1da515db7258
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 3c378a27
  carl: a9ebb309
---

# Review: 00012-add-audit-frictions-skill-v1

Diff range: `9aa759c374f04a2f5de32a4944467861d234fd1d..7b658b99760e6bf0f58b8814c533e260cb52c10a`

codex_rung_guard: not fired

## Review Summary

Full review of tasks 1 and 2. No critical finding. Two high findings: a lone surrogate breaks every documented `jq` read, and a scan where every transcript is unreadable exits 0.

- Alice, Blake and Bob (codex, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **Consolidation was corrected model-side.** The script left two shared findings in separate rows (surrogate output, truncated previews). They are merged below: 21 script rows became 19. The merged row keeps the higher severity.
- The coordinator reproduced both high findings with `docs/dev/tmp/probe_00012_c1.py`: `jq` exits 5 on all three filters, and the unreadable scan exits 0 with only an INFO finding.
- Bob's VERIFY item is that surrogate probe. It ran in this cycle and failed, so it was not queued. It is part of R1.
- On the real config dir the script exits 0 and `jq` reads the output: 6771 files, 18568 error events, 5 LOW findings.
- The fail-first replay was skipped by its runner (`No module named 'frictions_fixtures'` in the base worktree). The script and its tests are new in this PRD.
- One finding of Alice (`_cell` escaping) was re-worded before consolidation: a literal pipe in its text would split the table row.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟠 | One lone high surrogate in any error message (truncated tool output) makes the whole stdout JSON unreadable by jq. `json.dumps` emits `\ud83d`, and jq 1.7.1 exits 5 with "Invalid \uXXXX\uXXXX surrogate pair escape" (probed), so the SKILL.md jq reads fail and nothing can be presented. Only the Markdown write guards against surrogates, and no test covers either path. Fix: replace surrogates where the text enters (`_error_text`, e.g. `text.encode("utf-8", "replace").decode()`), and add a test that asserts stdout holds no surrogate | skills/audit-frictions/scripts/audit_frictions.py:436 | 1 | ALICE, BOB |
| R2 | [1/3] | 🟠 | `_walk` increments `scan.files` before opening the transcript. If every matching file denies access, `_check_scan` accepts a scan that read nothing and exits 0. Count successfully opened transcripts separately and add an all-unreadable regression test requiring exit 1 and empty stdout. | skills/audit-frictions/scripts/audit_frictions.py:219 | 1 | BOB |
| R3 | [2/3] | 🟡 | `_transcripts` is a second copy of the walk in `skills/audit-spend/scripts/audit_spend.py:146`. The PRD Risks section says shared walking code goes to lib if 00006 has landed, and it has (`prds/done/00006-route-audit-sessions-through-lib-v1.md`). Fix: move one walker to `lib/claude_paths.py`, taking an error callback and an optional project-name filter, and call it from both scripts | skills/audit-frictions/scripts/audit_frictions.py:194 | 1 | ALICE, BLAKE |
| R4 | [2/3] | 🟡 | The skill's presentation query cuts messages to 200 chars (7 of the top 10 real messages are longer); a hook-block prefix with its plugin path takes about 170 of them, so the block reason is mostly lost, which is the truncation misread the PRD exists to prevent | skills/audit-frictions/SKILL.md:51 | 2 | BLAKE, BOB |
| R5 | [1/3] | 🟡 | The Markdown report keeps only the 20 most frequent messages (11251 distinct ones omitted on this machine's transcripts) and says "The JSON output holds N more", but the skill deletes that JSON after the presentation, so most full messages are not kept anywhere | skills/audit-frictions/scripts/audit_frictions.py:379 | 1 | BLAKE |
| R6 | [1/3] | 🟡 | Unparsed-hook-block tables in the report are uncapped, one whole flattened message per cell: on real data the report is 1.4 MB and 6788 lines with 2721 such rows, and the only privacy warning sits at line 6606, after all of that verbatim output | skills/audit-frictions/scripts/audit_frictions.py:371 | 1 | BLAKE |
| R7 | [1/3] | 🟡 | Hook attribution loses quoted paths containing spaces. For `python3 "/plugins/cache/m/aegis/1/hooks/my guard.py"`, `SCRIPT.search` extracts `guard.py` and loses the plugin. Parse shell tokens with `shlex.split`, retain complete script paths and send malformed quoting to the raw bucket. | skills/audit-frictions/scripts/audit_frictions.py:140 | 1 | BOB |
| R8 | [1/3] | 🟡 | `SCRIPT.search` mistakes script-like arguments for the executing script. A bracketed `echo example.py` becomes an attributed hook despite having no script. Identify the executable or interpreter's script operand and test commands with incidental script filenames. | skills/audit-frictions/scripts/audit_frictions.py:140 | 1 | BOB |
| R9 | [1/3] | 🟡 | `json.loads` accepts nonstandard `NaN` and `Infinity` values inside objects, allowing malformed transcript rows to contribute events without incrementing `unparseable_lines`. Reject these constants through `parse_constant` and test the incomplete-scan finding. | skills/audit-frictions/scripts/audit_frictions.py:114 | 1 | BOB |
| R10 | [1/3] | 🟡 | Directory errors enter `unreadable_files` in filesystem traversal order. Sorting the returned transcript paths does not sort these recorded errors. Sort the error records by file and reason before rendering JSON and Markdown. | skills/audit-frictions/scripts/audit_frictions.py:204 | 1 | BOB |
| R11 | [1/3] | 🟡 | Finding titles interpolate file paths, commands and project names directly into Markdown. Embedded newlines split a finding across lines. Collapse line breaks in the rendered titles and project headings while preserving the original JSON values. Add a threshold fixture with a multiline filename. | skills/audit-frictions/scripts/audit_frictions.py:358 | 1 | BOB |
| R12 | [1/3] | 🟡 | `setdefault(project, _new_tally())` constructs six unused counters for every subsequent transcript in a project. Use `defaultdict(_new_tally)` and direct project lookup to allocate each tally once. | skills/audit-frictions/scripts/audit_frictions.py:173 | 1 | BOB |
| R13 | [1/3] | 🟡 | `Sandbox.report` repeats the report-file lookup already provided by `Sandbox.reports`. Replace `(path,) = self.work.rglob("*.md")` with `(path,) = self.reports()`. | skills/audit-frictions/scripts/frictions_fixtures.py:141 | 1 | BOB |
| R14 | [1/3] | 🟡 | Temporary JSON cleanup occurs only after successful presentation. A failed `jq` command can leave the complete private transcript output behind. Put creation, extraction and cleanup in one shell invocation with an EXIT trap that preserves failure status. | skills/audit-frictions/SKILL.md:80 | 2 | BOB |
| R15 | [1/3] | ⚪ | `_cell` escapes only the pipe character, so a message holding a backslash before a pipe (e.g. a quoted grep pattern in a raw hook block) renders with two backslashes before the pipe (probed). The pipe is then unescaped in GFM and breaks the table row. Escape backslashes before pipes | skills/audit-frictions/scripts/audit_frictions.py:338 | 1 | ALICE |
| R16 | [1/3] | ⚪ | The report-date assert accepts the local date as well as the UTC dates. This either-or hedge lets a local-date filename pass, although the script names the report by UTC `as_of`. Drop `local` from the set | skills/audit-frictions/scripts/test_audit_frictions_findings.py:124 | 1 | ALICE |
| R17 | [1/3] | ⚪ | `--project .` is rewritten to `-`, which every encoded project directory name contains, so it silently reports all projects while `scanned.project` claims a filter of "." | skills/audit-frictions/scripts/audit_frictions.py:211 | 1 | BLAKE |
| R18 | [1/3] | ⚪ | Counting logic lives in skill prose: the third jq query sums errors and hook blocks per project and ranks them, although the PRD says counting stays in the script and the prose stays thin | skills/audit-frictions/SKILL.md:55 | 2 | BLAKE |
| R19 | [1/3] | ⚪ | Fail-first replay stopped during collection because the overlay omitted `frictions_fixtures`. The replay runner needs to include test support modules. Its implementation belongs to the external review tooling and falls outside this PRD. | N/A | general | BOB |

## Alice

[ALICE] 🟠 One lone high surrogate in any error message (truncated tool output) makes the whole stdout JSON unreadable by jq. `json.dumps` emits `\ud83d`, and jq 1.7.1 exits 5 with "Invalid \uXXXX\uXXXX surrogate pair escape" (probed), so the SKILL.md jq reads fail and nothing can be presented. Only the Markdown write guards against surrogates, and no test covers either path. Fix: replace surrogates where the text enters (`_error_text`, e.g. `text.encode("utf-8", "replace").decode()`), and add a test that asserts stdout holds no surrogate | File: skills/audit-frictions/scripts/audit_frictions.py:436 | Task: 1
[ALICE] 🟡 `_transcripts` is a second copy of the walk in `skills/audit-spend/scripts/audit_spend.py:146`. The PRD Risks section says shared walking code goes to lib if 00006 has landed, and it has (`prds/done/00006-route-audit-sessions-through-lib-v1.md`). Fix: move one walker to `lib/claude_paths.py`, taking an error callback and an optional project-name filter, and call it from both scripts | File: skills/audit-frictions/scripts/audit_frictions.py:194 | Task: 1
[ALICE] ⚪ `_cell` escapes only the pipe character, so a message holding a backslash before a pipe (e.g. a quoted grep pattern in a raw hook block) renders with two backslashes before the pipe (probed). The pipe is then unescaped in GFM and breaks the table row. Escape backslashes before pipes | File: skills/audit-frictions/scripts/audit_frictions.py:338 | Task: 1
[ALICE] ⚪ The report-date assert accepts the local date as well as the UTC dates. This either-or hedge lets a local-date filename pass, although the script names the report by UTC `as_of`. Drop `local` from the set | File: skills/audit-frictions/scripts/test_audit_frictions_findings.py:124 | Task: 1

R1: fail
R2: pass
R3: pass
R4: pass
R6: pass
R7: fail
R8: pass
R9: pass
R10: pass
R11: pass
R12: pass
R13: pass

## Blake

[BLAKE] 🟡 The Markdown report keeps only the 20 most frequent messages (11251 distinct ones omitted on this machine's transcripts) and says "The JSON output holds N more", but the skill deletes that JSON after the presentation, so most full messages are not kept anywhere | File: skills/audit-frictions/scripts/audit_frictions.py:379 | Task: 1
[BLAKE] 🟡 The skill's presentation query cuts messages to 200 chars (7 of the top 10 real messages are longer); a hook-block prefix with its plugin path takes about 170 of them, so the block reason is mostly lost, which is the truncation misread the PRD exists to prevent | File: skills/audit-frictions/SKILL.md:51 | Task: 2
[BLAKE] 🟡 Unparsed-hook-block tables in the report are uncapped, one whole flattened message per cell: on real data the report is 1.4 MB and 6788 lines with 2721 such rows, and the only privacy warning sits at line 6606, after all of that verbatim output | File: skills/audit-frictions/scripts/audit_frictions.py:371 | Task: 1
[BLAKE] 🟡 PRD says shared walking code goes to the lib if 00006 has landed; 00006 is in prds/done, yet `_transcripts` is a near copy of skills/audit-spend/scripts/audit_spend.py:146 instead of a lib function | File: skills/audit-frictions/scripts/audit_frictions.py:194 | Task: 1
[BLAKE] ⚪ `--project .` is rewritten to `-`, which every encoded project directory name contains, so it silently reports all projects while `scanned.project` claims a filter of "." | File: skills/audit-frictions/scripts/audit_frictions.py:211 | Task: 1
[BLAKE] ⚪ Counting logic lives in skill prose: the third jq query sums errors and hook blocks per project and ranks them, although the PRD says counting stays in the script and the prose stays thin | File: skills/audit-frictions/SKILL.md:55 | Task: 2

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
[BOB] 🟠 `_walk` increments `scan.files` before opening the transcript. If every matching file denies access, `_check_scan` accepts a scan that read nothing and exits 0. Count successfully opened transcripts separately and add an all-unreadable regression test requiring exit 1 and empty stdout. | File: skills/audit-frictions/scripts/audit_frictions.py:219 | Task: 1
[BOB] 🟡 Hook attribution loses quoted paths containing spaces. For `python3 "/plugins/cache/m/aegis/1/hooks/my guard.py"`, `SCRIPT.search` extracts `guard.py` and loses the plugin. Parse shell tokens with `shlex.split`, retain complete script paths and send malformed quoting to the raw bucket. | File: skills/audit-frictions/scripts/audit_frictions.py:140 | Task: 1
[BOB] 🟡 `SCRIPT.search` mistakes script-like arguments for the executing script. A bracketed `echo example.py` becomes an attributed hook despite having no script. Identify the executable or interpreter's script operand and test commands with incidental script filenames. | File: skills/audit-frictions/scripts/audit_frictions.py:140 | Task: 1
[BOB] 🟡 `json.loads` accepts nonstandard `NaN` and `Infinity` values inside objects, allowing malformed transcript rows to contribute events without incrementing `unparseable_lines`. Reject these constants through `parse_constant` and test the incomplete-scan finding. | File: skills/audit-frictions/scripts/audit_frictions.py:114 | Task: 1
[BOB] 🟡 Directory errors enter `unreadable_files` in filesystem traversal order. Sorting the returned transcript paths does not sort these recorded errors. Sort the error records by file and reason before rendering JSON and Markdown. | File: skills/audit-frictions/scripts/audit_frictions.py:204 | Task: 1
[BOB] 🟡 Finding titles interpolate file paths, commands and project names directly into Markdown. Embedded newlines split a finding across lines. Collapse line breaks in the rendered titles and project headings while preserving the original JSON values. Add a threshold fixture with a multiline filename. | File: skills/audit-frictions/scripts/audit_frictions.py:358 | Task: 1
[BOB] 🟡 `setdefault(project, _new_tally())` constructs six unused counters for every subsequent transcript in a project. Use `defaultdict(_new_tally)` and direct project lookup to allocate each tally once. | File: skills/audit-frictions/scripts/audit_frictions.py:173 | Task: 1
[BOB] 🟡 `Sandbox.report` repeats the report-file lookup already provided by `Sandbox.reports`. Replace `(path,) = self.work.rglob("*.md")` with `(path,) = self.reports()`. | File: skills/audit-frictions/scripts/frictions_fixtures.py:141 | Task: 1
[BOB] 🟡 The skill presents messages truncated to 200 characters without requiring inspection of the complete message before diagnosing recurring errors. This repeats the failure described in the PRD. Require inspection of the full local message before attributing a cause and mark truncated previews explicitly. | File: skills/audit-frictions/SKILL.md:58 | Task: 2
[BOB] 🟡 Temporary JSON cleanup occurs only after successful presentation. A failed `jq` command can leave the complete private transcript output behind. Put creation, extraction and cleanup in one shell invocation with an EXIT trap that preserves failure status. | File: skills/audit-frictions/SKILL.md:80 | Task: 2

VERIFY:
[BOB] ⚪ Check the documented lone-surrogate case through the complete skill workflow. Generate a transcript containing an escaped lone high surrogate, run the script and all three documented `jq` filters, and check that each succeeds and the Markdown report preserves the escaped value. | File: skills/audit-frictions/scripts/audit_frictions.py:430 | Task: general

KNOWN:
[BOB] ⚪ Fail-first replay stopped during collection because the overlay omitted `frictions_fixtures`. The replay runner needs to include test support modules. Its implementation belongs to the external review tooling and falls outside this PRD. | File: N/A | Task: general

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

## Verification-check queue

No queue file. The one VERIFY item was run in this cycle.

Verdict: 19 findings
Tests: 1758 passed, 0 failed, 0 skipped (reused from last-verification.json at c0dd649)
