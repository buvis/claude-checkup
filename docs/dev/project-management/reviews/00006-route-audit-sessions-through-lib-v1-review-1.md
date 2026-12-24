---
prd: docs/dev/project-management/prds/wip/00006-route-audit-sessions-through-lib-v1.md
review: 1
date: 2026-12-24
head_sha: f695c0a5960c36a3dc096946f81d13cfaf23b06d
codex_thread_id: 01a2a907-cb38-7ac0-bf0d-69cdf66c1d38
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: fec56073
  carl: 5deccdc0
---

# Review: 00006-route-audit-sessions-through-lib-v1

Diff range: `ec93cd94a97b2b751093954b1bb0cf9bf5c3fafe..f695c0a5960c36a3dc096946f81d13cfaf23b06d`

codex_rung_guard: not fired

## Review Summary

Reviewed: 4 completed tasks against PRD 00006. No critical or high finding.

- Alice, Blake and Bob (codex) completed.
- Carl failed twice with exit 1: backend copilot, model gemini-3.8-flash, stderr `Model "gemini-3.8-flash" is not available.` The diff has no UI.
- The test counts were read by hand from the `dev/bin/release-checks` log. autopilot could not parse the pytest summary format, so it wrote no counts itself.
- Consolidation came from the script, then four rows were folded by hand into the row that names the same defect in other words: duplicate test, malformed manifest, missing future import, cache-copy remediation. Consensus was raised to match.
- Bob filed the malformed-manifest finding as out of scope because the design assigns it to PRD 00003. The design of PRD 00003 excludes `lib/plugins.py`, so no PRD owns it. It stays in scope here.
- The two fail-first replay lines were absorbed into the rows that name the same tests (finder `mech-check`).
- Bob's VERIFY item (inventory count) was not queued: command shape. It was run by hand: 90 skills on this machine, 43 of them from plugins. The exit criterion holds.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/3] | 🟡 | Plugin skills now produce `skill_unused` findings, but SKILL.md still says to fix them by editing the SKILL.md `description`. For a `plugin:skill` key that edits a cache copy, which the next plugin update overwrites. Say to change the plugin source instead (the design review log raised this) | skills/audit-sessions/SKILL.md:132 | 4 | ALICE, BOB |
| R2 | [2/3] | 🟡 | Duplicate test: `test_inventory_is_empty_without_skills` repeats `test_empty_config_dir_yields_empty_inventory` (skills/audit-sessions/scripts/test_inventory.py:36) with the same call and assertion. Delete the copy in test_parser_lib.py | skills/audit-sessions/scripts/test_parser_lib.py:221 | 4 | ALICE, BOB, mech-check |
| R3 | [2/3] | 🟡 | A wrongly shaped or non-UTF-8 installed_plugins.json aborts the whole analyzer, including all transcript findings, now that the inventory reads it (reproduced: `"plugins": []` raises AttributeError, a string record AttributeError, a numeric version TypeError, bad bytes UnicodeDecodeError); audit-config already guards these at skills/audit-config/scripts/checks_security.py:120 | skills/audit-sessions/scripts/parser.py:320 | general | BLAKE, BOB |
| R4 | [2/3] | ⚪ | The script now follows `CLAUDE_CONFIG_DIR`, but the Step 5 remediation targets are still hardcoded `~/.claude/...` paths. With the variable set, fixes go to a different config dir from the one audited | skills/audit-sessions/SKILL.md:130 | 4 | ALICE, BLAKE |
| R5 | [2/3] | ⚪ | The task and design contract require `from __future__ import annotations` in the new module, and it is missing. It still runs on Python 3.9 | lib/frontmatter.py:3 | 2 | ALICE, BOB |
| R6 | [1/3] | 🟡 | A missing or invalid-JSON manifest silently drops every plugin skill, so never_invoked is computed over personal skills only with no warning or report field, although read_installed_plugins says "the caller reports that" (lib/plugins.py:38) | skills/audit-sessions/scripts/parser.py:320 | general | BLAKE |
| R7 | [1/3] | 🟡 | `default=config_dir()` evaluates the environment before argument parsing. An unresolvable `CLAUDE_CONFIG_DIR=~missing-user` defeats a valid explicit flag and `--help`. Resolve the default after parsing and test both cases. | skills/audit-sessions/scripts/analyze.py:602 | 4 | BOB |
| R8 | [1/3] | 🟡 | `split("\n")` changes the previous `splitlines()` behavior. A Unicode line separator between `name` and `description` now folds both fields into the inventory key. Restore `splitlines()` and add a regression case. | lib/frontmatter.py:14 | 2 | BOB |
| R9 | [1/3] | 🟡 | Each block scalar copies every remaining line with `lines[index + 1 :]`. Multiple block fields cause quadratic copying. Iterate over subsequent indices and stop at the first unindented line. | lib/frontmatter.py:22 | 2 | BOB |
| R10 | [1/3] | 🟡 | The missing-library exit has no regression test. Copy `analyze.py` into a temporary matching directory structure without `lib`, invoke `--help`, and assert the failure message and nonzero exit. | skills/audit-sessions/scripts/test_parser_lib.py:178 | 3 | BOB |
| R11 | [1/3] | 🟡 | `_run_main` ignores the integer return code and its callers search raw output through redundant Boolean aliases. Assert successful completion, parse the JSON, and compare `skill_usage.never_invoked` directly with the expected inventory. | skills/audit-sessions/scripts/test_inventory.py:156 | 4 | BOB |
| R12 | [1/3] | 🟡 | Replay found five inventory cases passing on the old implementation. The missing-manifest cases cannot distinguish correct exclusion from ignoring the cache entirely. Add a positive control that activates the same cached skill through the manifest. | skills/audit-sessions/scripts/test_inventory.py:96 | 4 | BOB, mech-check |
| R13 | [1/3] | 🟡 | An unreadable cache directory can abort enumeration before the per-file exception handler runs. The design records this shared enumerator limitation outside the current file-reading contract. | skills/audit-sessions/scripts/parser.py:321 | 4 | BOB |
| R14 | [1/3] | ⚪ | The module docstring still says the script scans `~/.claude/projects/*/*.jsonl`, but the default now comes from `config_dir()` | skills/audit-sessions/scripts/analyze.py:4 | 4 | ALICE |
| R15 | [1/3] | ⚪ | The bootstrap inserts `lib` into `sys.path` unconditionally and drops the `if str(_LIB) not in sys.path` guard of the pattern it copies (skills/audit-context/scripts/audit_context.py:24). Under pytest, conftest has already inserted it, so the entry is duplicated | skills/audit-sessions/scripts/analyze.py:25 | 3 | ALICE |
| R16 | [1/3] | ⚪ | A JSONL line with an oversized integer raises a plain ValueError, which neither the per-line JSONDecodeError handler nor parse_session catches, so one bad line aborts the run instead of being skipped (reproduced) | lib/claude_paths.py:87 | general | BLAKE |
| R17 | [1/3] | ⚪ | iter_jsonl catches only OSError, so a non-UTF-8 file raises UnicodeDecodeError into callers with no handler (skills/audit-config/scripts/checks_permissions.py:192, lib/claude_paths.py:124); lib/tests/test_claude_paths.py:269 pins the raise | lib/claude_paths.py:98 | general | BLAKE |
| R18 | [1/3] | ⚪ | The PRD places the cache-layout regression test in test_analyze.py; it is in test_inventory.py instead (coverage is present) | skills/audit-sessions/scripts/test_inventory.py:57 | general | BLAKE |
| R19 | [1/3] | ⚪ | Confirm the reference-machine inventory exit criterion. From the repository root, run `PYTHONPATH=skills/audit-sessions/scripts python3 -c 'import analyze; skills = analyze.load_skill_inventory(analyze.config_dir()); print(len(skills), sum(":" in key for key in skills))'` and compare the totals with approximately 77 skills including 45 plugin skills. | skills/audit-sessions/scripts/parser.py:313 | 4 | BOB |

## Alice

[ALICE] 🟡 Plugin skills now produce `skill_unused` findings, but SKILL.md still says to fix them by editing the SKILL.md `description`. For a `plugin:skill` key that edits a cache copy, which the next plugin update overwrites. Say to change the plugin source instead (the design review log raised this) | File: skills/audit-sessions/SKILL.md:132 | Task: 4
[ALICE] 🟡 Duplicate test: `test_inventory_is_empty_without_skills` repeats `test_empty_config_dir_yields_empty_inventory` (skills/audit-sessions/scripts/test_inventory.py:36) with the same call and assertion. Delete the copy in test_parser_lib.py | File: skills/audit-sessions/scripts/test_parser_lib.py:221 | Task: 4
[ALICE] ⚪ The script now follows `CLAUDE_CONFIG_DIR`, but the Step 5 remediation targets are still hardcoded `~/.claude/...` paths. With the variable set, fixes go to a different config dir from the one audited | File: skills/audit-sessions/SKILL.md:130 | Task: 4
[ALICE] ⚪ The module docstring still says the script scans `~/.claude/projects/*/*.jsonl`, but the default now comes from `config_dir()` | File: skills/audit-sessions/scripts/analyze.py:4 | Task: 4
[ALICE] ⚪ The task and design contract require `from __future__ import annotations` in the new module, and it is missing. It still runs on Python 3.9 | File: lib/frontmatter.py:3 | Task: 2
[ALICE] ⚪ The bootstrap inserts `lib` into `sys.path` unconditionally and drops the `if str(_LIB) not in sys.path` guard of the pattern it copies (skills/audit-context/scripts/audit_context.py:24). Under pytest, conftest has already inserted it, so the entry is duplicated | File: skills/audit-sessions/scripts/analyze.py:25 | Task: 3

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

[BLAKE] 🟡 A wrongly shaped or non-UTF-8 installed_plugins.json aborts the whole analyzer, including all transcript findings, now that the inventory reads it (reproduced: `"plugins": []` raises AttributeError, a string record AttributeError, a numeric version TypeError, bad bytes UnicodeDecodeError); audit-config already guards these at skills/audit-config/scripts/checks_security.py:120 | File: skills/audit-sessions/scripts/parser.py:320 | Task: general
[BLAKE] 🟡 A missing or invalid-JSON manifest silently drops every plugin skill, so never_invoked is computed over personal skills only with no warning or report field, although read_installed_plugins says "the caller reports that" (lib/plugins.py:38) | File: skills/audit-sessions/scripts/parser.py:320 | Task: general
[BLAKE] ⚪ A JSONL line with an oversized integer raises a plain ValueError, which neither the per-line JSONDecodeError handler nor parse_session catches, so one bad line aborts the run instead of being skipped (reproduced) | File: lib/claude_paths.py:87 | Task: general
[BLAKE] ⚪ iter_jsonl catches only OSError, so a non-UTF-8 file raises UnicodeDecodeError into callers with no handler (skills/audit-config/scripts/checks_permissions.py:192, lib/claude_paths.py:124); lib/tests/test_claude_paths.py:269 pins the raise | File: lib/claude_paths.py:98 | Task: general
[BLAKE] ⚪ With CLAUDE_CONFIG_DIR set, the analyzer reads that directory but the skill's remediation step still writes to hardcoded ~/.claude paths | File: skills/audit-sessions/SKILL.md:130 | Task: general
[BLAKE] ⚪ The PRD places the cache-layout regression test in test_analyze.py; it is in test_inventory.py instead (coverage is present) | File: skills/audit-sessions/scripts/test_inventory.py:57 | Task: general

B1: pass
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
B14: fail
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

FIX:
- [BOB] 🟡 `default=config_dir()` evaluates the environment before argument parsing. An unresolvable `CLAUDE_CONFIG_DIR=~missing-user` defeats a valid explicit flag and `--help`. Resolve the default after parsing and test both cases. | File: skills/audit-sessions/scripts/analyze.py:602 | Task: 4
- [BOB] 🟡 `split("\n")` changes the previous `splitlines()` behavior. A Unicode line separator between `name` and `description` now folds both fields into the inventory key. Restore `splitlines()` and add a regression case. | File: lib/frontmatter.py:14 | Task: 2
- [BOB] 🟡 Each block scalar copies every remaining line with `lines[index + 1 :]`. Multiple block fields cause quadratic copying. Iterate over subsequent indices and stop at the first unindented line. | File: lib/frontmatter.py:22 | Task: 2
- [BOB] 🟡 The missing-library exit has no regression test. Copy `analyze.py` into a temporary matching directory structure without `lib`, invoke `--help`, and assert the failure message and nonzero exit. | File: skills/audit-sessions/scripts/test_parser_lib.py:178 | Task: 3
- [BOB] 🟡 `_run_main` ignores the integer return code and its callers search raw output through redundant Boolean aliases. Assert successful completion, parse the JSON, and compare `skill_usage.never_invoked` directly with the expected inventory. | File: skills/audit-sessions/scripts/test_inventory.py:156 | Task: 4
- [BOB] 🟡 Replay found five inventory cases passing on the old implementation. The missing-manifest cases cannot distinguish correct exclusion from ignoring the cache entirely. Add a positive control that activates the same cached skill through the manifest. | File: skills/audit-sessions/scripts/test_inventory.py:96 | Task: 4
- [BOB] 🟡 Replay found 15 parser cases passing on the old implementation. Most preserve existing behavior, but `test_inventory_is_empty_without_skills` duplicates `test_empty_config_dir_yields_empty_inventory` exactly. Remove the duplicate. | File: skills/audit-sessions/scripts/test_parser_lib.py:221 | Task: 3
- [BOB] ⚪ The new module omits the explicitly required `from __future__ import annotations`. Add it immediately after the module docstring. | File: lib/frontmatter.py:1 | Task: 2

VERIFY:
- [BOB] ⚪ Confirm the reference-machine inventory exit criterion. From the repository root, run `PYTHONPATH=skills/audit-sessions/scripts python3 -c 'import analyze; skills = analyze.load_skill_inventory(analyze.config_dir()); print(len(skills), sum(":" in key for key in skills))'` and compare the totals with approximately 77 skills including 45 plugin skills. | File: skills/audit-sessions/scripts/parser.py:313 | Task: 4

KNOWN:
- [BOB] 🟡 Malformed manifest structures can abort inventory loading. The design explicitly assigns manifest validation and diagnostics to PRD 00003. | File: skills/audit-sessions/scripts/parser.py:320 | Task: 4
- [BOB] 🟡 An unreadable cache directory can abort enumeration before the per-file exception handler runs. The design records this shared enumerator limitation outside the current file-reading contract. | File: skills/audit-sessions/scripts/parser.py:321 | Task: 4
- [BOB] ⚪ Plugin findings can prompt edits to disposable cache copies. The design records this remediation guidance issue separately from the inventory migration. | File: docs/dev/project-management/designs/00006-route-audit-sessions-through-lib-v1-design.md:83 | Task: general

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

Verdict: 19 findings
Tests: 426 passed, 0 failed, 0 skipped (suite run this cycle)
