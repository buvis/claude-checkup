---
prd: docs/dev/project-management/prds/wip/00015-add-audit-tombstones-skill-v1.md
review: 1
date: 2026-12-26
head_sha: 66f1ba96a343c753bbfeb754762e2b7a99bbd4a0
codex_thread_id: 01a2afcc-1a0a-7020-994f-218409f44b16
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 28cc83cb
  carl: c3874bbb
---

# Review: 00015-add-audit-tombstones-skill-v1

Diff range: `51a47be16183c2b7c99e03a4f4d3b0c5b4a3f224..66f1ba96a343c753bbfeb754762e2b7a99bbd4a0`

codex_rung_guard: not fired

## Review Summary

Full review of tasks 1 and 2. No critical finding. Three high findings: each one lets a dangling registration print green.

- Alice, Blake and Bob (codex, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **Consolidation was corrected model-side.** The script merged two different defects (exec-form hooks and quoted paths with operator characters) into one row. They are separate below. Bob's KNOWN entry on quoted paths is joined to Blake's high finding, and the mechanical replay line is joined to Bob's row on the same test: 23 script rows became 22.
- The coordinator reproduced all three high findings with a small script. A control case with a plain path gave HIGH.
- The Claude Code type documentation (read through Context7) confirms that no shell reads `command` when `args` is present, and that `statusLine` takes the same shape.
- `validate_skill.py` ran on `audit-tombstones` and on `audit-claude-config` in this cycle. Both passed. Bob's second VERIFY item, a live `audit-claude-config` run, was not done. It was not queued, because it is not a project verification command.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟠 | False green for a dangling registration when a quoted hook path holds spaces plus parentheses or an apostrophe. `python3 "/gone/Dropbox (Personal)/pidash.py"` with that exact artifact prints "green, no survivors" (reproduced). The word is re-parsed as a command line and the whole path is dropped. The spec calls a registration whose script is deleted the worst survivor. The claim in skills/audit-tombstones/SKILL.md:74 that the disk check still finds the file is no help once the file is gone | skills/audit-tombstones/scripts/tombstones.py:227 | 1 | BLAKE, BOB |
| R2 | [2/3] | 🟠 | Exec-form hooks (with `args`) are still parsed as shell text, so dangling registrations are missed and reported green. `{"command":"python3","args":["/gone/Bob's Mac/pidash.py"]}` and `{"command":"/gone/My Tools/pidash","args":["x"]}` both print green against the exact artifact path (reproduced). No shell reads these strings, so each should also be a literal path candidate | skills/audit-tombstones/scripts/tombstones.py:312 | 1 | ALICE, BLAKE |
| R3 | [1/3] | 🟠 | Settings deduplication can hide a live registration. If `settings.json` links to `missing/../settings.local.json`, `realpath` collapses both names to the same path. Opening the first raises `FileNotFoundError`, and the readable second file is skipped. Deduplicate after a successful read and add a regression test. | skills/audit-tombstones/scripts/tombstones.py:185 | 1 | BOB |
| R4 | [2/3] | 🟡 | `search budget exhausted` and `more than 100 matches` titles print the expanded pattern, while the contract says `<pattern>` in titles is the raw register text | skills/audit-tombstones/scripts/tombstones.py:288 | 1 | ALICE, BOB |
| R5 | [1/3] | 🟡 | [MECH] Six parameter cases pass against the base revision. All six exercise existing Step 5 conditions. The new tombstones case fails against the base as intended. Rewriting the existing cases is outside this PRD. | lib/tests/test_skipped_input_contract.py:112 | general | BOB, mech-check |
| R6 | [1/3] | 🟡 | `_registrations` tests `isinstance(group, dict)` twice and uses a `None` sentinel for `nested`; simpler: `if not isinstance(group, dict): yield None; continue`, then handle `"type"` and `group.get("hooks", [])` | skills/audit-tombstones/scripts/tombstones.py:159 | 1 | ALICE |
| R7 | [1/3] | 🟡 | `_is_registered` repeats the same `any(path_matches(...))` in both branches; simpler: set `names` to `candidates` when `"/" in pattern`, else to their basenames, then return one `any(path_matches(pattern, n) for n in names)` | skills/audit-tombstones/scripts/tombstones.py:318 | 1 | ALICE |
| R8 | [1/3] | 🟡 | Test helper `_counts` detects and parses two summary formats ("1 HIGH" or "HIGH: 1"), but the script emits only "<n> <severity>"; one `re.findall(r"(\d+) (CRITICAL/HIGH/MEDIUM/LOW/INFO)", summary)` on the upper-cased line replaces the branching | skills/audit-tombstones/scripts/test_tombstones.py:85 | 1 | ALICE |
| R9 | [1/3] | 🟡 | An entry whose artifacts are all bare names is never checked on disk, yet the report says "green, 1 tracked, no survivors" with the file present, and gives no incomplete notice. `./pidash.py` (a relative path) and `pidash/` also pass validation and silently become bare names, because normpath strips the slash before the relative-path test (reproduced for the bare name and `./`) | skills/audit-tombstones/scripts/tombstones.py:343 | 1 | BLAKE |
| R10 | [1/3] | 🟡 | The survivor list does not identify which registration survives. A HIGH line carries only the event, the artifact pattern and the settings file, so the pidash case prints six identical lines (the test at skills/audit-tombstones/scripts/test_tombstones.py:650 asserts this). With the script already deleted, the operator cannot tell which hooks to remove. The matched path could be shown without printing the command | skills/audit-tombstones/scripts/tombstones.py:338 | 1 | BLAKE |
| R11 | [1/3] | 🟡 | The disk walk examines entry 10,001 before enforcing the 10,000-entry budget. It also reports no exhaustion when the search ends exactly at the limit. Process the permitted entry, retain its match, then stop at `MAX_ENTRIES`. Test the exact probe count and boundary. | skills/audit-tombstones/scripts/tombstones.py:285 | 1 | BOB |
| R12 | [1/3] | 🟡 | Pattern validation substitutes `/dir` for every variable. `x/$HOME/../../old` becomes a valid bare name during validation but becomes the relative path `x/old` when HOME is `/Users/bob`. The disk walk then searches `/x/old`. Validate the normalized pattern against the actual directories before scanning. | skills/audit-tombstones/scripts/tombstones.py:89 | 1 | BOB |
| R13 | [1/3] | 🟡 | The disk walk silently treats `UnicodeEncodeError` as absence. A register path containing an unpaired surrogate can therefore produce green without a completed check. Report an incomplete check or reject the malformed artifact explicitly. Add a regression test. | skills/audit-tombstones/scripts/tombstones.py:256 | 1 | BOB |
| R14 | [1/3] | 🟡 | Both JSON readers accept nonstandard `NaN` and `Infinity` constants. A register containing `[NaN]` returns a malformed-entry report and exit 0 instead of the required invalid-JSON failure. Reject nonstandard constants through `parse_constant` in both readers and test their respective error outcomes. | skills/audit-tombstones/scripts/tombstones.py:120 | 1 | BOB |
| R15 | [1/3] | 🟡 | `statusLine` shares the hook argument reader even though the contract specifies only `statusLine.command`. An unrelated `statusLine.args` value can produce a false HIGH or INFO. Restrict argument processing to hook entries and test the distinction. | skills/audit-tombstones/scripts/tombstones.py:149 | 1 | BOB |
| R16 | [1/3] | 🟡 | The report test checks three isolated words. It passes if the instructions reverse the removal order or tell the operator never to ask. Assert the required order, reversal condition and consent instruction. | skills/audit-tombstones/scripts/test_tombstones.py:565 | 1 | BOB |
| R17 | [1/3] | 🟡 | `_finding_line` calls `location(finding)` twice for every nonempty location. Store the result once before formatting the optional suffix. | skills/audit-tombstones/scripts/tombstones.py:357 | 1 | BOB |
| R18 | [1/3] | 🟡 | `_entry_error` combines `next`, `filter` and `map` to find the first invalid artifact. Replace the nested iterator expression with a loop that returns the first error. | skills/audit-tombstones/scripts/tombstones.py:113 | 1 | BOB |
| R19 | [1/3] | ⚪ | No test pins the `MAX_NESTING` depth bound (no case reaches depth 3) or the `UnicodeEncodeError` "name counts as absent" branch at line 256 | skills/audit-tombstones/scripts/tombstones.py:225 | 1 | ALICE |
| R20 | [1/3] | ⚪ | Adds CLI flags `--config-dir` and `--project-dir`; the spec names only `--register` | skills/audit-tombstones/scripts/tombstones.py:395 | 1 | BLAKE |
| R21 | [1/3] | ⚪ | Cannot statically verify both skill-validator results. Run `python3 skills/audit-authoring/scripts/validate_skill.py skills/audit-tombstones` and repeat for `skills/audit-claude-config`. Require both exits to be zero. | skills/audit-tombstones/SKILL.md:1 | 2 | BOB |
| R22 | [1/3] | ⚪ | Cannot statically verify the umbrella report. Run `audit-claude-config` with the seeded pidash fixture and confirm its tombstones section lists six HIGH findings and one MEDIUM finding. Repeat with unreadable settings and confirm Step 5 names the incomplete check. | skills/audit-claude-config/SKILL.md:25 | 2 | BOB |

## Alice

[ALICE] 🟡 `_registrations` tests `isinstance(group, dict)` twice and uses a `None` sentinel for `nested`; simpler: `if not isinstance(group, dict): yield None; continue`, then handle `"type"` and `group.get("hooks", [])` | File: skills/audit-tombstones/scripts/tombstones.py:159 | Task: 1
[ALICE] 🟡 `_is_registered` repeats the same `any(path_matches(...))` in both branches; simpler: set `names` to `candidates` when `"/" in pattern`, else to their basenames, then return one `any(path_matches(pattern, n) for n in names)` | File: skills/audit-tombstones/scripts/tombstones.py:318 | Task: 1
[ALICE] 🟡 Test helper `_counts` detects and parses two summary formats ("1 HIGH" or "HIGH: 1"), but the script emits only "<n> <severity>"; one `re.findall(r"(\d+) (CRITICAL/HIGH/MEDIUM/LOW/INFO)", summary)` on the upper-cased line replaces the branching | File: skills/audit-tombstones/scripts/test_tombstones.py:85 | Task: 1
[ALICE] ⚪ No test pins the `MAX_NESTING` depth bound (no case reaches depth 3) or the `UnicodeEncodeError` "name counts as absent" branch at line 256 | File: skills/audit-tombstones/scripts/tombstones.py:225 | Task: 1
[ALICE] ⚪ `search budget exhausted` and `more than 100 matches` titles print the expanded pattern, while the contract says `<pattern>` in titles is the raw register text | File: skills/audit-tombstones/scripts/tombstones.py:288 | Task: 1
[ALICE] ⚪ A hook with `args` runs in exec form (no shell; from my knowledge of Claude Code, docs not re-checked), but its `command` is still shell-split, so a dangling registration whose literal executable path holds a space is not reported; SKILL.md does not list this limit | File: skills/audit-tombstones/scripts/tombstones.py:312 | Task: 1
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

[BLAKE] 🟠 False green for a dangling registration when a quoted hook path holds spaces plus parentheses or an apostrophe. `python3 "/gone/Dropbox (Personal)/pidash.py"` with that exact artifact prints "green, no survivors" (reproduced). The word is re-parsed as a command line and the whole path is dropped. The spec calls a registration whose script is deleted the worst survivor. The claim in skills/audit-tombstones/SKILL.md:74 that the disk check still finds the file is no help once the file is gone | File: skills/audit-tombstones/scripts/tombstones.py:227 | Task: 1
[BLAKE] 🟠 Exec-form hooks (with `args`) are still parsed as shell text, so dangling registrations are missed and reported green. `{"command":"python3","args":["/gone/Bob's Mac/pidash.py"]}` and `{"command":"/gone/My Tools/pidash","args":["x"]}` both print green against the exact artifact path (reproduced). No shell reads these strings, so each should also be a literal path candidate | File: skills/audit-tombstones/scripts/tombstones.py:312 | Task: 1
[BLAKE] 🟡 An entry whose artifacts are all bare names is never checked on disk, yet the report says "green, 1 tracked, no survivors" with the file present, and gives no incomplete notice. `./pidash.py` (a relative path) and `pidash/` also pass validation and silently become bare names, because normpath strips the slash before the relative-path test (reproduced for the bare name and `./`) | File: skills/audit-tombstones/scripts/tombstones.py:343 | Task: 1
[BLAKE] 🟡 The survivor list does not identify which registration survives. A HIGH line carries only the event, the artifact pattern and the settings file, so the pidash case prints six identical lines (the test at skills/audit-tombstones/scripts/test_tombstones.py:650 asserts this). With the script already deleted, the operator cannot tell which hooks to remove. The matched path could be shown without printing the command | File: skills/audit-tombstones/scripts/tombstones.py:338 | Task: 1
[BLAKE] ⚪ Adds CLI flags `--config-dir` and `--project-dir`; the spec names only `--register` | File: skills/audit-tombstones/scripts/tombstones.py:395 | Task: 1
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
- [BOB] 🟠 Settings deduplication can hide a live registration. If `settings.json` links to `missing/../settings.local.json`, `realpath` collapses both names to the same path. Opening the first raises `FileNotFoundError`, and the readable second file is skipped. Deduplicate after a successful read and add a regression test. | File: skills/audit-tombstones/scripts/tombstones.py:185 | Task: 1
- [BOB] 🟡 The disk walk examines entry 10,001 before enforcing the 10,000-entry budget. It also reports no exhaustion when the search ends exactly at the limit. Process the permitted entry, retain its match, then stop at `MAX_ENTRIES`. Test the exact probe count and boundary. | File: skills/audit-tombstones/scripts/tombstones.py:285 | Task: 1
- [BOB] 🟡 Pattern validation substitutes `/dir` for every variable. `x/$HOME/../../old` becomes a valid bare name during validation but becomes the relative path `x/old` when HOME is `/Users/bob`. The disk walk then searches `/x/old`. Validate the normalized pattern against the actual directories before scanning. | File: skills/audit-tombstones/scripts/tombstones.py:89 | Task: 1
- [BOB] 🟡 The disk walk silently treats `UnicodeEncodeError` as absence. A register path containing an unpaired surrogate can therefore produce green without a completed check. Report an incomplete check or reject the malformed artifact explicitly. Add a regression test. | File: skills/audit-tombstones/scripts/tombstones.py:256 | Task: 1
- [BOB] 🟡 Both JSON readers accept nonstandard `NaN` and `Infinity` constants. A register containing `[NaN]` returns a malformed-entry report and exit 0 instead of the required invalid-JSON failure. Reject nonstandard constants through `parse_constant` in both readers and test their respective error outcomes. | File: skills/audit-tombstones/scripts/tombstones.py:120 | Task: 1
- [BOB] 🟡 `statusLine` shares the hook argument reader even though the contract specifies only `statusLine.command`. An unrelated `statusLine.args` value can produce a false HIGH or INFO. Restrict argument processing to hook entries and test the distinction. | File: skills/audit-tombstones/scripts/tombstones.py:149 | Task: 1
- [BOB] 🟡 Limit findings print expanded patterns. Preserve the raw register pattern in budget and match-limit titles, including `~` and variable forms. | File: skills/audit-tombstones/scripts/tombstones.py:343 | Task: 1
- [BOB] 🟡 The report test checks three isolated words. It passes if the instructions reverse the removal order or tell the operator never to ask. Assert the required order, reversal condition and consent instruction. | File: skills/audit-tombstones/scripts/test_tombstones.py:565 | Task: 1
- [BOB] 🟡 `_finding_line` calls `location(finding)` twice for every nonempty location. Store the result once before formatting the optional suffix. | File: skills/audit-tombstones/scripts/tombstones.py:357 | Task: 1
- [BOB] 🟡 `_entry_error` combines `next`, `filter` and `map` to find the first invalid artifact. Replace the nested iterator expression with a loop that returns the first error. | File: skills/audit-tombstones/scripts/tombstones.py:113 | Task: 1

VERIFY:
- [BOB] ⚪ Cannot statically verify both skill-validator results. Run `python3 skills/audit-authoring/scripts/validate_skill.py skills/audit-tombstones` and repeat for `skills/audit-claude-config`. Require both exits to be zero. | File: skills/audit-tombstones/SKILL.md:1 | Task: 2
- [BOB] ⚪ Cannot statically verify the umbrella report. Run `audit-claude-config` with the seeded pidash fixture and confirm its tombstones section lists six HIGH findings and one MEDIUM finding. Repeat with unreadable settings and confirm Step 5 names the incomplete check. | File: skills/audit-claude-config/SKILL.md:25 | Task: 2

KNOWN:
- [BOB] ⚪ [MECH] Six parameter cases pass against the base revision. All six exercise existing Step 5 conditions. The new tombstones case fails against the base as intended. Rewriting the existing cases is outside this PRD. | File: lib/tests/test_skipped_input_contract.py:112 | Task: general
- [BOB] ⚪ Quoted paths containing operator characters or apostrophes can escape settings detection. The approved command-parsing contract explicitly accepts this limitation, and the skill documents it. | File: skills/audit-tombstones/SKILL.md:71 | Task: 1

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

## Verification-check queue

No queue file.

Verdict: 22 findings
Tests: 2071 passed, 0 failed, 0 skipped (reused from last-verification.json at 22a640b)
