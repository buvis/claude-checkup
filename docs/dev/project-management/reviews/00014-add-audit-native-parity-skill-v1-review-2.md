---
prd: docs/dev/project-management/prds/wip/00014-add-audit-native-parity-skill-v1.md
review: 2
date: 2026-12-26
head_sha: 2c3d690990d6e688f4f1a6fa063b730826a2b335
codex_thread_id: 01a2af96-5ac3-7032-b28b-9d7f75dc1adb
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: ecb1f2e1
  carl: 0a7fcdd8
---

# Review: 00014-add-audit-native-parity-skill-v1

Diff range: `7f7283d1975b2cab8c011c4dcef38e0e92e4e596..2c3d690990d6e688f4f1a6fa063b730826a2b335`

codex_rung_guard: not fired

## Review Summary

Incremental review of the cycle 1 rework (tasks 3 and 4). No critical or high finding. Every finding has one reviewer.

- Alice, Blake and Bob (codex, inlined prompt, prior thread passed for resume) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- No reviewer reports a cycle 1 rework finding as open. Blake repeats a part of the availability finding (R1): the skill text now states the limit, the report output does not.
- The mechanical fail-first replay names the test of R2, so `mech-check` is added to its finders.
- A live `audit-claude-config` run was not done.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [1/3] | 🟡 | `setting` and `env` probes test the latest published schema, not the installed Claude Code, and 4 of the 5 seed entries have no `min_version`. An old install still gets `available: yes` and stop-extending under a header naming its installed version, against the spec's "in the installed Claude Code". SKILL.md:46-49 discloses this, but the report output does not | skills/audit-native-parity/scripts/parity_report.py:202 | 1 | BLAKE |
| R2 | [1/3] | 🟡 | F1 Both valid Unicode cases pass against the previous revision. They protect existing behavior but do not pin the new recommendation formatting. | skills/audit-native-parity/scripts/test_parity_report_output.py:355 | 3 | BOB, mech-check |
| R3 | [1/3] | 🟡 | F2 `run_utf8` duplicates the existing `run` fixture's CLI arguments, fixture files and fake Claude setup. Reuse `run` with a scoped strict UTF-8 stdout wrapper. | skills/audit-native-parity/scripts/test_parity_report_output.py:322 | 3 | BOB |
| R4 | [1/3] | 🟡 | F3 Two adjacent tests repeat the missing-component setup and expected recommendations for `notify.py` and `fanout.workflow.js`. Extend the first test with the additional twins and keep rows, then assert one complete findings list. | skills/audit-native-parity/scripts/test_parity_report_output.py:156 | 3 | BOB |
| R5 | [1/3] | ⚪ | The rework took this test file from about 374 to 447 lines, past the 400-line split point that task 1 set. Move the stdout-encoding and exit-code sections into their own `test_parity_*.py` file, with the shared fixtures and constants in `conftest.py`. This finding is new and separate from the settled one about `test_parity_report.py`. | skills/audit-native-parity/scripts/test_parity_report_output.py:318 | 3 | ALICE |
| R6 | [1/3] | ⚪ | A not-live row becomes an INFO finding whose fix still says "fold it into ...; record the tombstone" or "add no new features". The house format says INFO never implies a fix (reference/conventions.md:30), and the umbrella remediation plan prints this as a Fix line | skills/audit-native-parity/scripts/parity_report.py:248 | 2 | BLAKE |
| R7 | [1/3] | ⚪ | A mistyped or nonexistent `--config` dir (or `CLAUDE_CONFIG_DIR`) exits 0 with every script component `live: no` and nothing unclassified, because every missing input is silently skipped. The report does not show which dir was read | skills/audit-native-parity/scripts/parity_report.py:182 | 1 | BLAKE |
| R8 | [1/3] | ⚪ | The PRD names no flags or probe fields, but the implementation adds `--config`, `--register`, `--schema`, `--json-only` and the register fields `setting`, `env`, `min_version` (literal B7 breach; they are documented and serve detection and tests, so no change is needed unless the rule is meant strictly) | skills/audit-native-parity/scripts/parity_report.py:313 | general | BLAKE |
| R9 | [1/3] | ⚪ | F4 The revised availability explanation says schema checks always use the latest release. `--schema` accepts any local snapshot, including an older one. | skills/audit-native-parity/SKILL.md:46 | 4 | BOB |
| R10 | [1/3] | ⚪ | F5 Dispatch IDs `568e9fd0` and `19037c57` each have two completion records with conflicting elapsed times in both metrics files. This makes their recorded durations ambiguous. | docs/dev/project-management/autopilot/dispatch-metrics.jsonl:776 | general | BOB |

### Auto-dismissed (ledger)

- [BLAKE] ⚪ The shipped register marks notify.py `partial`, so the spec's happy path (notify.py, flag present, fold candidate with named tombstone) yields `stop-extending` and no tombstone. All five seeds are `partial`, so a default run can never emit `fold`; the tests cover `fold` only with a `full` fixture. The spec does not state the seed verdicts | File: skills/audit-native-parity/references/parity-register.json:5 — single-voice; the design decided partial seeds and a fixture register for the fold path
- [BLAKE] ⚪ The report must end with the how-to-proceed block, but the script output ends at `Summary:`. SKILL.md Step 2 lists what the report shows and never tells the model to close the presented report with the "How to proceed" section | File: skills/audit-native-parity/SKILL.md:39 — single-voice
- [BLAKE] ⚪ Base names are taken with `rsplit("/")`, but workflow sources come from `os.scandir().path`, which uses `\` on Windows. There the whole path becomes the component name, so a registered workflow reads as not live and also shows as unclassified, against "identified by its file base name". CI runs Ubuntu only | File: skills/audit-native-parity/scripts/parity_report.py:198 — single-voice

## Alice

[ALICE] ⚪ The rework took this test file from about 374 to 447 lines, past the 400-line split point that task 1 set. Move the stdout-encoding and exit-code sections into their own `test_parity_*.py` file, with the shared fixtures and constants in `conftest.py`. This finding is new and separate from the settled one about `test_parity_report.py`. | File: skills/audit-native-parity/scripts/test_parity_report_output.py:318 | Task: 3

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

[BLAKE] 🟡 `setting` and `env` probes test the latest published schema, not the installed Claude Code, and 4 of the 5 seed entries have no `min_version`. An old install still gets `available: yes` and stop-extending under a header naming its installed version, against the spec's "in the installed Claude Code". SKILL.md:46-49 discloses this, but the report output does not | File: skills/audit-native-parity/scripts/parity_report.py:202 | Task: 1
[BLAKE] ⚪ The shipped register marks notify.py `partial`, so the spec's happy path (notify.py, flag present, fold candidate with named tombstone) yields `stop-extending` and no tombstone. All five seeds are `partial`, so a default run can never emit `fold`; the tests cover `fold` only with a `full` fixture. The spec does not state the seed verdicts | File: skills/audit-native-parity/references/parity-register.json:5 | Task: 1
[BLAKE] ⚪ The report must end with the how-to-proceed block, but the script output ends at `Summary:`. SKILL.md Step 2 lists what the report shows and never tells the model to close the presented report with the "How to proceed" section | File: skills/audit-native-parity/SKILL.md:39 | Task: 2
[BLAKE] ⚪ A not-live row becomes an INFO finding whose fix still says "fold it into ...; record the tombstone" or "add no new features". The house format says INFO never implies a fix (reference/conventions.md:30), and the umbrella remediation plan prints this as a Fix line | File: skills/audit-native-parity/scripts/parity_report.py:248 | Task: 2
[BLAKE] ⚪ Base names are taken with `rsplit("/")`, but workflow sources come from `os.scandir().path`, which uses `\` on Windows. There the whole path becomes the component name, so a registered workflow reads as not live and also shows as unclassified, against "identified by its file base name". CI runs Ubuntu only | File: skills/audit-native-parity/scripts/parity_report.py:198 | Task: 1
[BLAKE] ⚪ A mistyped or nonexistent `--config` dir (or `CLAUDE_CONFIG_DIR`) exits 0 with every script component `live: no` and nothing unclassified, because every missing input is silently skipped. The report does not show which dir was read | File: skills/audit-native-parity/scripts/parity_report.py:182 | Task: 1
[BLAKE] ⚪ The PRD names no flags or probe fields, but the implementation adds `--config`, `--register`, `--schema`, `--json-only` and the register fields `setting`, `env`, `min_version` (literal B7 breach; they are documented and serve detection and tests, so no change is needed unless the rule is meant strictly) | File: skills/audit-native-parity/scripts/parity_report.py:313 | Task: general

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

[BOB] 🟡 F1 Both valid Unicode cases pass against the previous revision. They protect existing behavior but do not pin the new recommendation formatting. | File: skills/audit-native-parity/scripts/test_parity_report_output.py:355 | Task: 3
[BOB] 🟡 F2 `run_utf8` duplicates the existing `run` fixture's CLI arguments, fixture files and fake Claude setup. Reuse `run` with a scoped strict UTF-8 stdout wrapper. | File: skills/audit-native-parity/scripts/test_parity_report_output.py:322 | Task: 3
[BOB] 🟡 F3 Two adjacent tests repeat the missing-component setup and expected recommendations for `notify.py` and `fanout.workflow.js`. Extend the first test with the additional twins and keep rows, then assert one complete findings list. | File: skills/audit-native-parity/scripts/test_parity_report_output.py:156 | Task: 3
[BOB] ⚪ F4 The revised availability explanation says schema checks always use the latest release. `--schema` accepts any local snapshot, including an older one. | File: skills/audit-native-parity/SKILL.md:46 | Task: 4
[BOB] ⚪ F5 Dispatch IDs `568e9fd0` and `19037c57` each have two completion records with conflicting elapsed times in both metrics files. This makes their recorded durations ambiguous. | File: docs/dev/project-management/autopilot/dispatch-metrics.jsonl:776 | Task: general

FIX:
- F1 — skills/audit-native-parity/scripts/test_parity_report_output.py:355 — Retain valid Unicode coverage and assert that the new dispatcher recommendation preserves Unicode twin names.
- F2 — skills/audit-native-parity/scripts/test_parity_report_output.py:322 — Wrap the existing `run` fixture with `contextlib.redirect_stdout` and retain the byte-level assertions.
- F3 — skills/audit-native-parity/scripts/test_parity_report_output.py:156 — Consolidate the overlapping tests while preserving checks for ordering, severity, tombstones and distinct twin names.
- F4 — skills/audit-native-parity/SKILL.md:46 — Qualify the latest-release statement with “By default” and identify the supplied file as the schema source when `--schema` is present.

VERIFY:
- (none)

KNOWN:
- F5 — Duplicate completion records originate in the Autopilot dispatch metrics workflow. Changing its writer falls outside this parity skill PRD.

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
D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Verification-check queue

No queue file. No lens named a runnable check.

Verdict: 10 findings
Tests: 1948 passed, 0 failed, 0 skipped (reused from last-verification.json at f97abf4)
