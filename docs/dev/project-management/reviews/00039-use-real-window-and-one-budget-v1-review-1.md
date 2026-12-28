---
prd: docs/dev/project-management/prds/wip/00039-use-real-window-and-one-budget-v1.md
review: 1
date: 2026-12-28
head_sha: 6ec43e3b0c55893d1eeef6ae536b0bb9bef891ab
codex_thread_id: 01a2bc54-5244-7ed0-950f-2d2ba61ebb49
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 580e2c56
  carl: 581b22bc
---

# Review: 00039-use-real-window-and-one-budget-v1

Diff range: `7c58b04795af8c108e4ef78591aa6ec3314104b6..6ec43e3b0c55893d1eeef6ae536b0bb9bef891ab`

codex_rung_guard: not fired

## Review Summary

Reviewed: 7 completed tasks (full review)
PRDs checked: 00039-use-real-window-and-one-budget-v1

### Agent Status

- Alice: available
- Blake: available
- Bob: available (codex, inlined prompt)
- Carl: unavailable. The copilot backend exited 1 twice (first run and the one retry): `Model "gemini-3.8-flash" is not available.` The diff holds no UI code.

Context pack: ok.

Consolidation: script, then corrected on the model side. The script gave 18 rows, each with one finder. Four pairs of them name one defect in the same place in different words, so they are merged here (R1 to R4), and four mechanical rows are added (R13 to R16). Refs are numbered again after that.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟡 | The listing size counts the skills of plugins set to `false` under `enabledPlugins`, which the client does not list, so a disabled plugin can cause a false "skill listing needs N characters" finding (reproduced with `enabledPlugins: {"tool@m": false}`); the PRD's "not listed" rule names only header keys, so this is a PRD gap | skills/audit-authoring/scripts/check_authoring.py:448 | 5 | ALICE, BLAKE |
| R2 | [2/3] | 🟡 | `_listed_skills` silently ignores a `when_to_use` or `disable-model-invocation` field that the header parser finds too complex (for example `when_to_use: 2 files changed`, or a plain value wrapped onto a second line): its text disappears from the size, no "unreadable" note appears, and a warning can be missed (reproduced: size 6312). Report unreadable listing fields and add regression cases for both keys | skills/audit-authoring/scripts/check_authoring.py:454 | 5 | BLAKE, BOB |
| R3 | [2/3] | 🟡 | `_budget_findings` skips the whole listing check when unrelated `permissions` or `permissions.deny` data has the wrong type (for example `"deny": null`), although the fraction and the model are usable, and no note says that the budget was not checked (reproduced). Check that settings is a dictionary independently of the deny-rule validation; add a case with a valid fraction, malformed deny rules and an overfull listing | skills/audit-authoring/scripts/check_authoring.py:429 | 5 | BLAKE, BOB |
| R4 | [2/3] | 🟡 | New ratio assertions were added to three existing tests (`prose_tokens`, `config_tokens`, `mcp_*`) whose code this PRD does not change; they pass against the base revision. Remove those unrelated additions and keep the new shared-budget tests | lib/tests/test_tokens.py:56 | 1 | ALICE, BOB, mech-check |
| R5 | [1/3] | 🟡 | Redundant new tests: `test_context_window_help_states_the_old_rule_in_no_spelling` repeats `test_help_names_no_fixed_window`; `test_explicit_window_of_zero_wins_and_has_no_percentage` repeats the `window=0` cases of `test_window_source_is_the_flag_when_a_window_is_given` | skills/audit-context/scripts/test_audit_context_window.py:133 | 3 | ALICE |
| R6 | [1/3] | 🟡 | `OLDER_ID` accepts impossible dates such as `claude-opus-4-5-20261301`, assigning the older limits instead of the other-Claude limits | lib/context_window.py:10 | 2 | BOB |
| R7 | [1/3] | 🟡 | `json.loads` accepts `NaN` and `Infinity` in malformed settings, so such a project file can select the model instead of entering `skipped` | skills/audit-context/scripts/audit_context.py:142 | 3 | BOB |
| R8 | [1/3] | 🟡 | The standalone context skill's new warning condition has no regression test; the added contract test checks only the full audit | lib/tests/test_skipped_input_contract.py:142 | 6 | BOB |
| R9 | [1/3] | 🟡 | Two new precedence tests can pass against the old 200K fallback without reading the requested model source; assert `window_source` or use `_LARGE` against an absent user model | skills/audit-context/scripts/test_audit_context_window.py:25 | 3 | BOB, mech-check |
| R10 | [1/3] | 🟡 | The FIFO availability guard also skips the independent deeply nested JSON cases on platforms without `mkfifo` | skills/audit-context/scripts/test_audit_context_window.py:117 | 3 | BOB |
| R11 | [1/3] | 🟡 | `listing_base` matches `OLDER_ID` twice for every older model through its call to `model_window`; extract the older-window calculation into one helper | lib/context_window.py:43 | 2 | BOB |
| R12 | [1/3] | 🟡 | An explicitly empty description with a nonempty `when_to_use` produces a leading ` - ` and counts the usage text; the behavior of the client for that case is not measured | lib/skill_listing.py:16 | 5 | BOB |
| R13 | [1/3] | 🟡 | 21 touched tests pass against the pre-change code, among them `test_listing_warning_matches_the_client` and `test_small_budget_is_only_reported_when_a_skill_is_listed` | skills/audit-authoring/scripts/test_authoring_run.py | general | mech-check |
| R14 | [1/3] | 🟡 | 25 touched tests pass against the pre-change code, among them `test_window_follows_the_top_level_model` and `test_explicit_window_wins_over_bad_settings` | skills/audit-context/scripts/test_audit_context.py | general | mech-check |
| R15 | [1/3] | 🟡 | 2 touched tests pass against the pre-change code: `test_note_says_the_counts_are_estimates` | skills/audit-context/scripts/test_audit_context_output.py | general | mech-check |
| R16 | [1/3] | 🟡 | 2 touched tests pass against the pre-change code: `test_main_prints_skipped_paths_with_the_existing_fields`, `test_config_dir_option_wins_over_the_environment` | skills/audit-context/scripts/test_audit_context_skipped.py | general | mech-check |
| R17 | [1/3] | ⚪ | Two test names are stale after the rule change: `..._in_place_of_not_set` names a note that no longer exists, and `..._description_is_ignored_not_unreadable` covers skills that now count by name | skills/audit-authoring/scripts/test_authoring_run.py:331 | 5 | ALICE |
| R18 | [1/3] | ⚪ | The context audit still charges hidden skills for their entire frontmatter, which can trigger a warning for text that the client does not list; the PRD changes listing eligibility only in audit-authoring | skills/audit-context/scripts/audit_context.py:196 | general | BOB |

## Alice

Four findings: R1, R4, R5, R17.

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

Three findings: R1, R2, R3. That the client drops disabled plugins is Blake's knowledge of Claude Code, not a measurement.

B1: fail. All other B rules: pass.

## Bob

Eleven findings: R2, R3, R4, R6, R7, R8, R9, R10, R11 (FIX), R12 (VERIFY), R18 (KNOWN).

R1: fail
R2: fail
R3: fail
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

VERIFY bucket: R12. Not queued: command shape (it asks for a comparison in the client, not a project check).

## Mechanical checks

- Tautological shapes: none in 131 test functions.
- Fail-first replay: 295 touched tests ran, 236 failed against the base, 59 passed (R4, R9, R13 to R16); 2 test files could not be collected at the base, so their tests fail there.

The gate command prints no `PASS/FAIL/SKIP/EXIT` line, so `review-stage` recorded no counts. The count below comes from the pytest summary in this cycle's gate log (`dev/bin/release-checks`, exit 0).

Verdict: 18 findings
Tests: 3777 passed (suite run this cycle)
