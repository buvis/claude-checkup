---
prd: docs/dev/project-management/prds/wip/00014-add-audit-native-parity-skill-v1.md
review: 1
date: 2026-12-26
head_sha: 7f7283d1975b2cab8c011c4dcef38e0e92e4e596
codex_thread_id: 01a2af96-5ac3-7032-b28b-9d7f75dc1adb
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 568e9fd0
  carl: 19037c57
---

# Review: 00014-add-audit-native-parity-skill-v1

Diff range: `b5ab1f885d56742c9ecbb6257e2ea0adc3874693..7f7283d1975b2cab8c011c4dcef38e0e92e4e596`

codex_rung_guard: not fired

## Review Summary

Full review of tasks 1 and 2. No critical finding. One high finding: the recommendation of a registered script that is not named in the settings is missing from the findings, so the full audit loses it.

- Alice, Blake and Bob (codex, inlined prompt) completed. Context pack: ok.
- Carl failed twice with exit 1: backend copilot, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- **Consolidation was corrected model-side.** The script left two shared findings in separate rows (surrogate output, availability from the published schema). They are merged below: 24 script rows became 22. The merged row keeps the higher severity.
- The coordinator confirmed the high finding: the default run on the real config gives INFO without a recommendation for `notify.py` and `track_cost.py`, and `~/.claude/hooks/dispatch.py:129` launches `track_cost.py`.
- The coordinator reproduced the surrogate crash: a register label with a lone surrogate gives a `UnicodeEncodeError` traceback in text mode.
- Bob's first VERIFY item (`validate_skill.py`) ran in this cycle and passed. His second item, a live `audit-claude-config` run, was not done. It was not queued, because it is not a project verification command.
- The fail-first replay could not collect the two new test files at the base, because the script is new in this PRD.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [1/3] | 🟠 | A recommendation other than keep on a script-named component with live=no is replaced by an INFO "not found in the config surface", so no fold or stop-extending finding is raised. The spec says entries for components that are not enumerated still get verdicts. A real default run here shows this for notify.py and track_cost.py. Both files exist, and track_cost.py is launched by a dispatcher (~/.claude/hooks/dispatch.py:129). The text table still says stop-extending, but the umbrella audit collects findings only, so the recommendation (and a full-verdict fold candidate) is lost there. | skills/audit-native-parity/scripts/parity_report.py:241 | 2 | BLAKE |
| R2 | [3/3] | 🟡 | SKILL.md says `available: no` means a check failed "on this machine". The `setting` and `env` probes read the latest published schema, not the installed Claude Code, and only `min_version` is local. So `available: yes` can be wrong on an old install, and the user is not told. A `none` entry without a probe also shows `no` although no check ran. Reword to state both. | skills/audit-native-parity/SKILL.md:46 | 2 | ALICE, BLAKE, BOB |
| R3 | [2/3] | 🟡 | `load_schema` tests `path is None` twice. One `if/else` that sets both `source` and `content` is simpler. | skills/audit-native-parity/scripts/parity_report.py:138 | 1 | ALICE, BOB |
| R4 | [2/3] | 🟡 | F1 Text output can raise an uncaught UnicodeEncodeError. A register component containing an escaped lone surrogate reaches print outside the error handler and produces a traceback. | skills/audit-native-parity/scripts/parity_report.py:327 | 1 | ALICE, BOB |
| R5 | [1/3] | 🟡 | `source.rsplit("/", 1)[-1]` reimplements `os.path.basename`, which `skills/audit-frictions/scripts/audit_frictions.py:152` already uses. On Windows the `os.scandir` path ends in a backslash plus the file name, so a workflow's base name becomes its full path. A registered workflow then reads as not found and every workflow shows as unclassified (from reading the code, not run on Windows). Use `os.path.basename(source)`; `os` is already imported. | skills/audit-native-parity/scripts/parity_report.py:198 | 1 | ALICE |
| R6 | [1/3] | 🟡 | The critical happy path (notify.py, flag present, gives a fold candidate with a named tombstone) does not happen with the shipped register. notify.py is seeded as partial, so the result is stop-extending with no tombstone. The tests reach the fold path only with a synthetic "full" entry. | skills/audit-native-parity/references/parity-register.json:5 | 1 | BLAKE |
| R7 | [1/3] | 🟡 | The umbrella run does not carry the report over. audit-claude-config records only status, counts and findings. The component/twin/verdict/recommendation matrix and the tombstone JSON are not findings, keep rows produce nothing, and the fold finding says "record the tombstone" without naming its contents. The merged report therefore has no real native-parity section and does not meet the per-component success metric. | skills/audit-claude-config/SKILL.md:37 | 2 | BLAKE |
| R8 | [1/3] | 🟡 | The register cannot be maintained by a plugin user. The default register sits in the plugin cache and an update replaces it. The suggested workaround (--register with a private copy) is never passed by audit-claude-config and has no default user location. Components that the user classifies come back as unclassified in the full audit, or their entries are lost on update. | skills/audit-native-parity/SKILL.md:32 | 2 | BLAKE |
| R9 | [1/3] | 🟡 | F2 Python's JSON decoder accepts NaN and Infinity. A schema containing `{"properties":{"autoMode":NaN}}` passes validation and produces a false availability result despite invalid JSON. | skills/audit-native-parity/scripts/parity_report.py:69 | 1 | BOB |
| R10 | [1/3] | 🟡 | F3 The register accepts file paths as component names. Registering `/h/notify.py` produces a missing registered component and an unclassified `notify.py` for the same hook. | skills/audit-native-parity/scripts/parity_report.py:89 | 1 | BOB |
| R11 | [1/3] | 🟡 | F4 A dangling settings symlink raises FileNotFoundError and is silently skipped. The audit can report an empty config surface when a configured settings target is missing. | skills/audit-native-parity/scripts/parity_report.py:183 | 1 | BOB |
| R12 | [1/3] | 🟡 | F5 The redirect test serves an empty response body. It cannot detect a regression that reads an unbounded redirect body before refusing the redirect. | skills/audit-native-parity/scripts/test_parity_report.py:320 | 1 | BOB |
| R13 | [1/3] | 🟡 | F6 `has_twin` describes a verdict requirement incorrectly. A legal `none` entry can have a twin. The subsequent list construction and removal also obscure the null exception. | skills/audit-native-parity/scripts/parity_report.py:86 | 1 | BOB |
| R14 | [1/3] | ⚪ | The test file is 555 lines, but task 1 said to split it past 400. Moving the schema section (lines 166-349) to a `test_parity_schema.py`, with the shared `BAD_FILES` in conftest, brings it under 400. | skills/audit-native-parity/scripts/test_parity_report.py:166 | 1 | ALICE |
| R15 | [1/3] | ⚪ | A mistyped `--config` directory counts as empty: the run exits 0, reports 0 unclassified and never says the directory is missing. Reproduced. Fail with exit 1 when an explicit `--config` is not a directory. | skills/audit-native-parity/scripts/parity_report.py:320 | 1 | ALICE |
| R16 | [1/3] | ⚪ | Newline flattening of finding lines (line 285) and of the stderr line (line 324) has no test that pins it. `test_table_cells_escape_pipes_and_flatten_newlines` inspects only six-cell lines, so removing either `_one_line` call should leave the tests green (from reading, no mutation run). | skills/audit-native-parity/scripts/parity_report.py:285 | 1 | ALICE |
| R17 | [1/3] | ⚪ | A shell-wrapped hook is mis-enumerated (verified). `bash -c "python3 /h/x.py --quiet"` yields no component, so the script is silently missing and not reported as unclassified. `bash -c "python3 x.py"` yields a bogus component named "python3 x.py". | skills/audit-native-parity/scripts/parity_report.py:189 | 1 | BLAKE |
| R18 | [1/3] | ⚪ | The spec says the report ends with the how-to-proceed block. The script output ends at the Summary line, and Step 2 of the skill never tells the model to append the "How to proceed" section to what it shows. Tombstones are also printed as bare JSON lines with no heading or label. | skills/audit-native-parity/SKILL.md:39 | 2 | BLAKE |
| R19 | [1/3] | ⚪ | Unspecified surface: the CLI adds --config, --register, --schema and --json-only, the register format adds setting, env and min_version fields beyond component/twin/verdict, and there is an extra "registered component not found" finding. | skills/audit-native-parity/scripts/parity_report.py:312 | general | BLAKE |
| R20 | [1/3] | ⚪ | F9 Both conventions references are inline code instead of the requested Markdown links. | skills/audit-native-parity/SKILL.md:22 | 2 | BOB |
| R21 | [1/3] | ⚪ | Cannot statically verify: the new skill passes the create-skill validator. | N/A | 2 | BOB |
| R22 | [1/3] | ⚪ | Cannot statically verify: the umbrella audit produces a native-parity dashboard section. The assumptions record confirms the live run was omitted. | docs/dev/project-management/meta/assumptions.md:22 | 2 | BOB |

## Alice

[ALICE] 🟡 `source.rsplit("/", 1)[-1]` reimplements `os.path.basename`, which `skills/audit-frictions/scripts/audit_frictions.py:152` already uses. On Windows the `os.scandir` path ends in a backslash plus the file name, so a workflow's base name becomes its full path. A registered workflow then reads as not found and every workflow shows as unclassified (from reading the code, not run on Windows). Use `os.path.basename(source)`; `os` is already imported. | File: skills/audit-native-parity/scripts/parity_report.py:198 | Task: 1
[ALICE] 🟡 SKILL.md says `available: no` means a check failed "on this machine". The `setting` and `env` probes read the latest published schema, not the installed Claude Code, and only `min_version` is local. So `available: yes` can be wrong on an old install, and the user is not told. A `none` entry without a probe also shows `no` although no check ran. Reword to state both. | File: skills/audit-native-parity/SKILL.md:46 | Task: 2
[ALICE] ⚪ The test file is 555 lines, but task 1 said to split it past 400. Moving the schema section (lines 166-349) to a `test_parity_schema.py`, with the shared `BAD_FILES` in conftest, brings it under 400. | File: skills/audit-native-parity/scripts/test_parity_report.py:166 | Task: 1
[ALICE] ⚪ `print` sits outside the error handling. A lone surrogate in a hook command (the JSON escape `\ud800`) crashes text mode with a `UnicodeEncodeError` traceback instead of the one-line stderr contract. Reproduced; the assumptions log had listed it as not run. | File: skills/audit-native-parity/scripts/parity_report.py:327 | Task: 1
[ALICE] ⚪ A mistyped `--config` directory counts as empty: the run exits 0, reports 0 unclassified and never says the directory is missing. Reproduced. Fail with exit 1 when an explicit `--config` is not a directory. | File: skills/audit-native-parity/scripts/parity_report.py:320 | Task: 1
[ALICE] ⚪ Newline flattening of finding lines (line 285) and of the stderr line (line 324) has no test that pins it. `test_table_cells_escape_pipes_and_flatten_newlines` inspects only six-cell lines, so removing either `_one_line` call should leave the tests green (from reading, no mutation run). | File: skills/audit-native-parity/scripts/parity_report.py:285 | Task: 1
[ALICE] ⚪ `load_schema` tests `path is None` twice. One `if/else` that sets both `source` and `content` is simpler. | File: skills/audit-native-parity/scripts/parity_report.py:138 | Task: 1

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

[BLAKE] 🟠 A recommendation other than keep on a script-named component with live=no is replaced by an INFO "not found in the config surface", so no fold or stop-extending finding is raised. The spec says entries for components that are not enumerated still get verdicts. A real default run here shows this for notify.py and track_cost.py. Both files exist, and track_cost.py is launched by a dispatcher (~/.claude/hooks/dispatch.py:129). The text table still says stop-extending, but the umbrella audit collects findings only, so the recommendation (and a full-verdict fold candidate) is lost there. | File: skills/audit-native-parity/scripts/parity_report.py:241 | Task: 2
[BLAKE] 🟡 Availability is not tied to the installed Claude Code. The setting and env probes read the latest schema published on schemastore.org, and only notify.py carries a min_version. An older install is therefore told that autoMode, workflows, telemetry and cron twins are available when only the newest release may have them. The spec asks whether the twin exists in the installed version. | File: skills/audit-native-parity/scripts/parity_report.py:204 | Task: 1
[BLAKE] 🟡 The critical happy path (notify.py, flag present, gives a fold candidate with a named tombstone) does not happen with the shipped register. notify.py is seeded as partial, so the result is stop-extending with no tombstone. The tests reach the fold path only with a synthetic "full" entry. | File: skills/audit-native-parity/references/parity-register.json:5 | Task: 1
[BLAKE] 🟡 The umbrella run does not carry the report over. audit-claude-config records only status, counts and findings. The component/twin/verdict/recommendation matrix and the tombstone JSON are not findings, keep rows produce nothing, and the fold finding says "record the tombstone" without naming its contents. The merged report therefore has no real native-parity section and does not meet the per-component success metric. | File: skills/audit-claude-config/SKILL.md:37 | Task: 2
[BLAKE] 🟡 The register cannot be maintained by a plugin user. The default register sits in the plugin cache and an update replaces it. The suggested workaround (--register with a private copy) is never passed by audit-claude-config and has no default user location. Components that the user classifies come back as unclassified in the full audit, or their entries are lost on update. | File: skills/audit-native-parity/SKILL.md:32 | Task: 2
[BLAKE] ⚪ A shell-wrapped hook is mis-enumerated (verified). `bash -c "python3 /h/x.py --quiet"` yields no component, so the script is silently missing and not reported as unclassified. `bash -c "python3 x.py"` yields a bogus component named "python3 x.py". | File: skills/audit-native-parity/scripts/parity_report.py:189 | Task: 1
[BLAKE] ⚪ The spec says the report ends with the how-to-proceed block. The script output ends at the Summary line, and Step 2 of the skill never tells the model to append the "How to proceed" section to what it shows. Tombstones are also printed as bare JSON lines with no heading or label. | File: skills/audit-native-parity/SKILL.md:39 | Task: 2
[BLAKE] ⚪ Unspecified surface: the CLI adds --config, --register, --schema and --json-only, the register format adds setting, env and min_version fields beyond component/twin/verdict, and there is an extra "registered component not found" finding. | File: skills/audit-native-parity/scripts/parity_report.py:312 | Task: general

B1: fail
B2: pass
B3: pass
B4: pass
B5: pass
B6: fail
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

[BOB] 🟡 F1 Text output can raise an uncaught UnicodeEncodeError. A register component containing an escaped lone surrogate reaches print outside the error handler and produces a traceback. | File: skills/audit-native-parity/scripts/parity_report.py:327 | Task: 1
[BOB] 🟡 F2 Python's JSON decoder accepts NaN and Infinity. A schema containing `{"properties":{"autoMode":NaN}}` passes validation and produces a false availability result despite invalid JSON. | File: skills/audit-native-parity/scripts/parity_report.py:69 | Task: 1
[BOB] 🟡 F3 The register accepts file paths as component names. Registering `/h/notify.py` produces a missing registered component and an unclassified `notify.py` for the same hook. | File: skills/audit-native-parity/scripts/parity_report.py:89 | Task: 1
[BOB] 🟡 F4 A dangling settings symlink raises FileNotFoundError and is silently skipped. The audit can report an empty config surface when a configured settings target is missing. | File: skills/audit-native-parity/scripts/parity_report.py:183 | Task: 1
[BOB] 🟡 F5 The redirect test serves an empty response body. It cannot detect a regression that reads an unbounded redirect body before refusing the redirect. | File: skills/audit-native-parity/scripts/test_parity_report.py:320 | Task: 1
[BOB] 🟡 F6 `has_twin` describes a verdict requirement incorrectly. A legal `none` entry can have a twin. The subsequent list construction and removal also obscure the null exception. | File: skills/audit-native-parity/scripts/parity_report.py:86 | Task: 1
[BOB] 🟡 F7 `load_schema` tests `path is None` twice to select the source and its content. Assign both in the existing fetch and file branches. | File: skills/audit-native-parity/scripts/parity_report.py:138 | Task: 1
[BOB] ⚪ F8 The skill describes `available: no` as a failed check, although entries without probes also receive it. Unclassified scripts also display `live: -` despite being detected. | File: skills/audit-native-parity/SKILL.md:46 | Task: 2
[BOB] ⚪ F9 Both conventions references are inline code instead of the requested Markdown links. | File: skills/audit-native-parity/SKILL.md:22 | Task: 2
[BOB] ⚪ Cannot statically verify: the new skill passes the create-skill validator. | File: N/A | Task: 2
[BOB] ⚪ Cannot statically verify: the umbrella audit produces a native-parity dashboard section. The assumptions record confirms the live run was omitted. | File: docs/dev/project-management/meta/assumptions.md:22 | Task: 2

FIX:
- F1 — skills/audit-native-parity/scripts/parity_report.py:327 — Handle output encoding errors inside the CLI error boundary. Add a strict UTF-8 output regression test.
- F2 — skills/audit-native-parity/scripts/parity_report.py:69 — Reject nonstandard numeric constants through `parse_constant`. Test all three JSON input types.
- F3 — skills/audit-native-parity/scripts/parity_report.py:89 — Reject directory-qualified script names during register validation. Preserve free labels.
- F4 — skills/audit-native-parity/scripts/parity_report.py:183 — Distinguish an absent settings entry from a broken symlink. Test both settings filenames.
- F5 — skills/audit-native-parity/scripts/test_parity_report.py:320 — Serve a redirect with a withheld body and assert immediate HTTP 301 failure before releasing it.
- F6 — skills/audit-native-parity/scripts/parity_report.py:86 — Rename the flag `requires_twin` and skip the permitted null twin directly during field validation.
- F7 — skills/audit-native-parity/scripts/parity_report.py:138 — Assign `source` alongside `content` in each branch.
- F8 — skills/audit-native-parity/SKILL.md:46 — Document absent probes and distinguish unclassified table placeholders from free-label liveness.
- F9 — skills/audit-native-parity/SKILL.md:22 — Link both references to `../../reference/conventions.md`.

VERIFY:
- Skill validation — Run `python3 skills/audit-authoring/scripts/validate_skill.py skills/audit-native-parity` and require exit 0.
- Umbrella integration — Run `audit-claude-config` in normal and fast modes. Confirm both dashboards include native-parity findings.

KNOWN:
- (none)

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

No queue file.

Verdict: 22 findings
Tests: 1943 passed, 0 failed, 0 skipped (reused from last-verification.json at 3bf14f6)
