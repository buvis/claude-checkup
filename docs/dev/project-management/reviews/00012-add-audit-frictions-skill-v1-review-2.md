---
prd: docs/dev/project-management/prds/wip/00012-add-audit-frictions-skill-v1.md
review: 2
date: 2026-12-26
head_sha: 1ca730922c6f185eb49d1e93e67c05ec0a805457
codex_thread_id: 01a2af3d-6a10-7e41-bc62-1da515db7258
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 62ba4613
  carl: d2036ddc
---

# Review: 00012-add-audit-frictions-skill-v1

Diff range: `7b658b99760e6bf0f58b8814c533e260cb52c10a..1ca730922c6f185eb49d1e93e67c05ec0a805457`

codex_rung_guard: not fired

## Review Summary

Incremental review of the cycle 1 rework (tasks 3 and 4). No critical or high finding.

- Alice, Blake and Bob (codex, inlined prompt, prior thread passed for resume) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- The coordinator ran `docs/dev/tmp/probe_00012_c1.py` again. Both cycle 1 high findings are fixed: all three documented `jq` filters exit 0 on a lone surrogate, and an all-unreadable scan exits 1.
- **Consolidation was corrected model-side.** The script left two shared findings of Alice and Bob in separate rows (lost read errors, surrogate test coverage). They are merged below: 14 script rows became 12. The merged rows keep Bob's higher severity.
- R4 merges two findings of Blake (the null command and the exact "Blocked bash" phrase), as the script did.
- The fail-first replay was skipped by its runner (`No module named pytest`).

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟡 | When every transcript fails to open, `_check_scan` now discards the collected read errors and prints the same diagnostic as an empty directory. Include the unreadable count and an underlying error on stderr while preserving exit 1 and empty stdout. Assert the diagnostic in the new permission test. | skills/audit-frictions/scripts/audit_frictions.py:222 | 3 | ALICE, BOB |
| R2 | [2/3] | 🟡 | The surrogate fixtures exercise string messages only. The new sanitation of tool names, edited paths and list-form message content has no regression coverage. Add fixtures for all three and assert preserved attribution and UTF-8-safe output. | skills/audit-frictions/scripts/test_audit_frictions.py:500 | 3 | ALICE, BOB |
| R3 | [1/3] | 🟡 | The rework adds `NEEDS_PERMISSIONS`, a copy of the inline `skipif` already on `test_unreadable_file_and_directory_are_listed_and_scan_continues` (skills/audit-frictions/scripts/test_audit_frictions.py:449). Define the marker once above that test and use `@NEEDS_PERMISSIONS` there too | skills/audit-frictions/scripts/test_audit_frictions.py:485 | 3 | ALICE |
| R4 | [1/3] | 🟡 | Bash commands are a listed input of the miner, but it never reads them (only Edit/Write paths are kept). A hook block whose message lacks the phrase "Blocked bash" gets command null and can never raise a hook-blocked finding. A 30-day run on real transcripts gave null for 268 validate_commit_msg.py and 259 dispatch.py blocks. | skills/audit-frictions/scripts/audit_frictions.py:101 | 1 | BLAKE |
| R5 | [1/3] | 🟡 | `_add_file` registers a project before opening its transcript. One readable project and one wholly unreadable project now produce `scanned.files == 1` and `scanned.projects == 2`, with misleading zero counts for the unreadable project. Move tally creation inside the successful open and test this mixed case. | skills/audit-frictions/scripts/audit_frictions.py:178 | 3 | BOB |
| R6 | [1/3] | 🟡 | `_clean` replaces lone surrogates with `?` before aggregation. Ten modified-since-read errors on `a\ud83d.txt` and ten on `a?.txt` therefore manufacture a MEDIUM finding for one file. Preserve distinct aggregation keys and use distinguishable, JSON-safe representations for malformed text. Add a collision regression test. | skills/audit-frictions/scripts/audit_frictions.py:87 | 3 | BOB |
| R7 | [1/3] | 🟡 | Filesystem-derived project names and unreadable filenames still bypass `_clean`. A filename decoded through `surrogateescape` can leave lone surrogates in stdout JSON despite the new sanitation contract. Apply safe conversion to filesystem-derived report fields and test a non-UTF-8 project name. | skills/audit-frictions/scripts/audit_frictions.py:214 | 3 | BOB |
| R8 | [1/3] | 🟡 | `_strings` recursively collects every JSON string solely to check UTF-8 encoding. Replace the helper and loop with `json.dumps(out, ensure_ascii=False).encode("utf-8")`, which checks nested keys and values without a custom traversal. | skills/audit-frictions/scripts/test_audit_frictions.py:490 | 3 | BOB |
| R9 | [1/3] | 🟡 | The new instruction for reading a complete cut message prints it through one unbounded Bash call. A single message exceeding the Bash output limit remains truncated. Document indexed, bounded slices for reading the complete message from either `messages` or `raw_blocks`. | skills/audit-frictions/SKILL.md:60 | 4 | BOB |
| R10 | [1/3] | ⚪ | The report says the JSON output holds N more distinct messages, but the skill writes that JSON to a scratch file and deletes it after the presentation. After a skill run, only the top 20 messages remain (raw hook blocks aside). | skills/audit-frictions/SKILL.md:82 | 2 | BLAKE |
| R11 | [1/3] | ⚪ | One invalid UTF-8 byte stops the read of the whole transcript at that point. The lost lines are not counted in unparseable_lines; the file is only listed as unreadable, although the spec says malformed lines are counted. | skills/audit-frictions/scripts/audit_frictions.py:187 | 1 | BLAKE |
| R12 | [1/3] | ⚪ | Dispatch IDs `3c378a27` and `a9ebb309` each have two completion records with conflicting elapsed times in both metrics files. The Autopilot metrics writer owns these generated records and lies outside this audit skill's scope. | docs/dev/project-management/autopilot/dispatch-metrics.jsonl:714 | general | BOB |

### Auto-dismissed (ledger)

- [BLAKE] 🟡 The Markdown report caps messages at 20 but writes every raw hook block whole, one table cell each, per project, and the privacy note appears only after those tables. File: skills/audit-frictions/scripts/audit_frictions.py:365. Reason: single-voice (cycle 1 finding R6)

## Alice

[ALICE] 🟡 The rework adds `NEEDS_PERMISSIONS`, a copy of the inline `skipif` already on `test_unreadable_file_and_directory_are_listed_and_scan_continues` (skills/audit-frictions/scripts/test_audit_frictions.py:449). Define the marker once above that test and use `@NEEDS_PERMISSIONS` there too | File: skills/audit-frictions/scripts/test_audit_frictions.py:485 | Task: 3
[ALICE] ⚪ Surrogate cleaning is tested only for string tool_result content. All `_surrogate_rows` use strings with tool name Bash and no file path, so removing `_clean` from the text-block list branch, the tool name or the file path fails no test. Add one surrogate row with list content and one Edit row with a surrogate in file_path and in the tool name of another call | File: skills/audit-frictions/scripts/audit_frictions.py:95 | Task: 3
[ALICE] ⚪ When no transcript can be opened, `_check_scan` raises before the report is built, so the recorded `unreadable_files` reasons are dropped. stderr says only "no transcript scanned under <root>" and does not show a permission or read error. Add the unreadable count and the first reason to that message | File: skills/audit-frictions/scripts/audit_frictions.py:222 | Task: 3

R1: fail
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

[BLAKE] 🟡 Bash commands are a listed input of the miner, but it never reads them (only Edit/Write paths are kept). A hook block whose message lacks the phrase "Blocked bash" gets command null and can never raise a hook-blocked finding. A 30-day run on real transcripts gave null for 268 validate_commit_msg.py and 259 dispatch.py blocks. | File: skills/audit-frictions/scripts/audit_frictions.py:101 | Task: 1
[BLAKE] 🟡 The Markdown report caps messages at 20 but writes every raw hook block whole, one table cell each, per project. Real transcripts hold 2588 distinct raw blocks (3955 events), so a default run puts thousands of rows of verbatim tool output into the tracked docs/dev/project-management tree. The privacy note appears only after those tables. | File: skills/audit-frictions/scripts/audit_frictions.py:365 | Task: 1
[BLAKE] ⚪ The blocked binary is taken only from the exact phrase "Blocked bash" followed by a backtick token. The spec says to take it from the message's backtick token when present, so a hook that words its block differently gets no command. | File: skills/audit-frictions/scripts/audit_frictions.py:44 | Task: 1
[BLAKE] ⚪ The report says the JSON output holds N more distinct messages, but the skill writes that JSON to a scratch file and deletes it after the presentation. After a skill run, only the top 20 messages remain (raw hook blocks aside). | File: skills/audit-frictions/SKILL.md:82 | Task: 2
[BLAKE] ⚪ One invalid UTF-8 byte stops the read of the whole transcript at that point. The lost lines are not counted in unparseable_lines; the file is only listed as unreadable, although the spec says malformed lines are counted. | File: skills/audit-frictions/scripts/audit_frictions.py:187 | Task: 1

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
[BOB] 🟡 `_add_file` registers a project before opening its transcript. One readable project and one wholly unreadable project now produce `scanned.files == 1` and `scanned.projects == 2`, with misleading zero counts for the unreadable project. Move tally creation inside the successful open and test this mixed case. | File: skills/audit-frictions/scripts/audit_frictions.py:178 | Task: 3
[BOB] 🟡 `_clean` replaces lone surrogates with `?` before aggregation. Ten modified-since-read errors on `a\ud83d.txt` and ten on `a?.txt` therefore manufacture a MEDIUM finding for one file. Preserve distinct aggregation keys and use distinguishable, JSON-safe representations for malformed text. Add a collision regression test. | File: skills/audit-frictions/scripts/audit_frictions.py:87 | Task: 3
[BOB] 🟡 Filesystem-derived project names and unreadable filenames still bypass `_clean`. A filename decoded through `surrogateescape` can leave lone surrogates in stdout JSON despite the new sanitation contract. Apply safe conversion to filesystem-derived report fields and test a non-UTF-8 project name. | File: skills/audit-frictions/scripts/audit_frictions.py:214 | Task: 3
[BOB] 🟡 When every transcript fails to open, `_check_scan` now discards the collected read errors and prints the same diagnostic as an empty directory. Include the unreadable count and an underlying error on stderr while preserving exit 1 and empty stdout. Assert the diagnostic in the new permission test. | File: skills/audit-frictions/scripts/audit_frictions.py:222 | Task: 3
[BOB] 🟡 The surrogate fixtures exercise string messages only. The new sanitation of tool names, edited paths and list-form message content has no regression coverage. Add fixtures for all three and assert preserved attribution and UTF-8-safe output. | File: skills/audit-frictions/scripts/test_audit_frictions.py:500 | Task: 3
[BOB] 🟡 `_strings` recursively collects every JSON string solely to check UTF-8 encoding. Replace the helper and loop with `json.dumps(out, ensure_ascii=False).encode("utf-8")`, which checks nested keys and values without a custom traversal. | File: skills/audit-frictions/scripts/test_audit_frictions.py:490 | Task: 3
[BOB] 🟡 The new instruction for reading a complete cut message prints it through one unbounded Bash call. A single message exceeding the Bash output limit remains truncated. Document indexed, bounded slices for reading the complete message from either `messages` or `raw_blocks`. | File: skills/audit-frictions/SKILL.md:60 | Task: 4

VERIFY:
- (none)

KNOWN:
[BOB] ⚪ Dispatch IDs `3c378a27` and `a9ebb309` each have two completion records with conflicting elapsed times in both metrics files. The Autopilot metrics writer owns these generated records and lies outside this audit skill's scope. | File: docs/dev/project-management/autopilot/dispatch-metrics.jsonl:714 | Task: general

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

No queue file. No lens named a runnable check.

Verdict: 12 findings
Tests: 1777 passed, 0 failed, 0 skipped (reused from last-verification.json at ca2bc67)
