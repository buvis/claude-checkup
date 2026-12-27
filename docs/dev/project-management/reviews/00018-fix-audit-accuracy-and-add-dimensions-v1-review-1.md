---
prd: docs/dev/project-management/prds/wip/00018-fix-audit-accuracy-and-add-dimensions-v1.md
review: 1
date: 2026-12-27
head_sha: 3d42fc92c977b9717b2a98ff8add379325af87fb
codex_thread_id: 01a2b946-230b-7b50-9840-2d80b9f18e9e
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 465e1775
  carl: 4fcbb9f1
---

# Review: 00018-fix-audit-accuracy-and-add-dimensions-v1

Diff range: `8d5b6f443b94971790d3f36d7cc9dfddb4c393a8..3d42fc92c977b9717b2a98ff8add379325af87fb`

codex_rung_guard: not fired

## Review Summary

Reviewed: 6 completed tasks
PRDs checked: 00018-fix-audit-accuracy-and-add-dimensions-v1

### Agent Status

- Alice: available
- Blake: available
- Bob: available (codex, inlined prompt)
- Carl: unavailable. The copilot backend exited 1 twice (first run and the one retry): `Model "gemini-3.8-flash" is not available.` The diff holds no UI code.

Context pack: ok. Consolidation: script, with one hand merge: the script listed Alice's and Blake's CHANGELOG findings (same defect, same file and line) as R2 and R5. They are one row here, R2, and the ref R5 is unused.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [1/3] | 🟠 | Reading a named pipe as settings, a skill, a hook or a manifest can hang the entire audit. Check for regular files before reading, including before calling the shared manifest reader. Add a CLI regression test with a FIFO and timeout. | skills/audit-authoring/scripts/check_authoring.py:232 | general | BOB |
| R2 | [2/3] | 🟡 | `dead_references` also emits the CHANGELOG.md finding, so its name hides a second, unrelated check (the PRD lists it under R4 hygiene, not R8a). Move lines 159-169 into a `_changelog_findings(skill_dir)` helper that `run` calls per skill, and point the CHANGELOG test at it; the report stays the same | skills/audit-authoring/scripts/check_authoring.py:159 | 2 | ALICE, BLAKE |
| R3 | [1/3] | 🟡 | `_body` and `_descriptions` each repeat the same SKILL.md `read_text(encoding="utf-8", errors="replace")` with `OSError` handling. Extract one `_read_skill(skill_dir)` that returns the text or None and use it in both places | skills/audit-authoring/scripts/check_authoring.py:414 | 5 | ALICE |
| R4 | [1/3] | 🟡 | No test covers an unreadable SKILL.md counting toward "N skill descriptions unreadable" (the `except OSError` branch); removing the `unreadable += 1` there fails no test. Add a `run` case with a directory named SKILL.md | skills/audit-authoring/scripts/check_authoring.py:417 | 5 | ALICE |
| R6 | [1/3] | 🟡 | non_executable_scripts takes the first token of every raw fenced line and does not join backslash continuations. So `python3 -m pytest \` followed by `  scripts/test_x.py` flags the test file as "run by path" (reproduced), although R4 says interpreter-run scripts and test files are never flagged. _commands already joins continuations for the deny check | skills/audit-authoring/scripts/check_authoring.py:193 | R4 | BLAKE |
| R7 | [1/3] | 🟡 | The instruction "Never drop a hit whose path starts with `${CLAUDE_PLUGIN_ROOT}`" cannot work. The placeholder is substituted in a SKILL.md body, so the model reads an absolute path, while the script's titles keep the literal placeholder as written. The guard never matches, and the preceding "Drop a hit when..." rule can then discard real plugin-root hits | skills/audit-authoring/SKILL.md:75 | wire check_authoring | BLAKE |
| R8 | [1/3] | 🟡 | A relative `--config` makes both placeholder expansions relative, so `_run_target` rejects valid script invocations. Make the discovery root absolute and test `--config .` with both placeholders. | skills/audit-authoring/scripts/check_authoring.py:175 | 3 | BOB |
| R9 | [1/3] | 🟡 | `file.resolve()` runs outside the exception handler. An `OSError` or `RuntimeError` during candidate resolution aborts the audit despite the explicit no-match contract. Guard both sides of the comparison and test a failing candidate alongside a valid script. | skills/audit-authoring/scripts/check_authoring.py:208 | 3 | BOB |
| R10 | [1/3] | 🟡 | Splitting before stripping quotes truncates `"scripts/my tool.sh"` and misses a non-executable script. Extract the complete quoted first word and add a fixture with spaces in the filename. | skills/audit-authoring/scripts/check_authoring.py:194 | 3 | BOB |
| R11 | [1/3] | 🟡 | `_uncommented` loses quote state across continued lines. A `#` inside a continued double-quoted argument can discard a subsequent denied command. Preserve quote state across continuations and test that case. | skills/audit-authoring/scripts/check_authoring.py:330 | 4 | BOB |
| R12 | [1/3] | 🟡 | Non-string entries in `permissions.deny` are silently discarded. Validate the list elements and return the required unreadable-settings INFO for malformed lists. Add a mixed-type fixture. | skills/audit-authoring/scripts/check_authoring.py:249 | 4 | BOB |
| R13 | [1/3] | 🟡 | `_manifest_notes` accepts a missing `plugins` key or a nonempty mapping containing only unusable records. Both can silently exclude every cached plugin. Distinguish an explicitly empty mapping from malformed data and test both cases. | skills/audit-authoring/scripts/check_authoring.py:440 | 5 | BOB |
| R14 | [1/3] | 🟡 | The budget check repeats the entire deny-rule extraction solely to check settings validity. Pass the validation result from the settings check instead. | skills/audit-authoring/scripts/check_authoring.py:396 | 5 | BOB |
| R15 | [1/3] | 🟡 | Each skill file is read four times and its body scanned three times. Read each skill once in `run` and share the numbered code entries and original text through private helpers while retaining the public signatures. | skills/audit-authoring/scripts/check_authoring.py:454 | general | BOB |
| R16 | [1/3] | 🟡 | The two filesystem-error tests duplicate the same stat interception logic. Extract one parametrized fixture that raises for the selected filename and delegates other calls. | skills/audit-authoring/scripts/test_authoring_checks.py:512 | general | BOB |
| R17 | [1/3] | 🟡 | The fence tests do not cover lowercasing the first language word or ignoring subsequent info words. Add a `BASH` fence with extra metadata containing a denied command. | skills/audit-authoring/scripts/test_authoring_checks.py:786 | 4 | BOB |
| R18 | [1/3] | ⚪ | No test ends a shell fence on a trailing backslash, so the rule that a join never crosses a fence end (and the final flush) is unpinned; the reported line of a joined command (its first physical line) is not asserted either | skills/audit-authoring/scripts/check_authoring.py:325 | 4 | ALICE |
| R19 | [1/3] | ⚪ | The module docstring says the file tests discovery and dead references only, but it also holds the non-executable script and denied instruction tests | skills/audit-authoring/scripts/test_authoring_checks.py:1 | 4 | ALICE |
| R20 | [1/3] | ⚪ | The `audit-authoring` row in the README does not mention the new dead path, non-executable script, denied instruction and listing budget checks | README.md:19 | general | ALICE |
| R21 | [1/3] | ⚪ | R8b takes deny words from `Bash(<word>...)` entries, but _BLANKET accepts only `word:*`, `word *` and `word*`. Entries such as `Bash(curl)` or `Bash(rm -rf:*)` are ignored with no note. This is narrower than the PRD text (it does avoid flagging every `git` call) | skills/audit-authoring/scripts/check_authoring.py:42 | R8b | BLAKE |
| R22 | [1/3] | ⚪ | For a partly literal DENY dict the INFO says "only settings deny rules are checked", but the literal aegis keys are still merged and checked, so the report contradicts its own MEDIUM findings | skills/audit-authoring/scripts/check_authoring.py:301 | R8b | BLAKE |
| R23 | [1/3] | ⚪ | non_executable_scripts has an extra plugin_root parameter; the PRD signature is non_executable_scripts(skill_dir) | skills/audit-authoring/scripts/check_authoring.py:187 | R4 | BLAKE |
| R24 | [1/3] | ⚪ | Behavior beyond the PRD: INFO notes for an unreadable plugin manifest, unreadable descriptions, an invalid budget value and unreadable settings; extra head/tail pipe advice in the fix text; and a model-side hit-dropping step in SKILL.md (lines 73-77) | skills/audit-authoring/scripts/check_authoring.py:354 | general | BLAKE |
| R25 | [1/3] | ⚪ | The budget finding title appends " (estimate)" to the specified "skill descriptions use <n> tokens, budget <b>" | skills/audit-authoring/scripts/check_authoring.py:384 | R8d | BLAKE |
| R26 | [1/3] | ⚪ | Quoted shell separators and heredoc contents can produce false deny findings. The reviewed design explicitly accepts these limits of the line-based scanner. | skills/audit-authoring/scripts/check_authoring.py:347 | 4 | BOB |
| R27 | [1/3] | ⚪ | Fileless `head` and `tail` pipelines can receive false MEDIUM findings under newer aegis versions. The PRD explicitly requires matching literal DENY keys. | skills/audit-authoring/scripts/check_authoring.py:348 | 4 | BOB |

## Alice

Six findings: R2, R3, R4, R18, R19, R20.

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

Eight findings: R2, R6, R7, R21, R22, R23, R24, R25.

B1, B3, B6, B7, B15: fail. All other B rules: pass.

## Bob

Thirteen findings: R1, R8 to R17, and the two accepted limits R26 and R27.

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

VERIFY bucket: none, so no check is queued.

## Mechanical checks

- Tautological shapes: none in 60 test functions.
- Fail-first replay: both test files fail to import against the base, because the script they test is new.

The gate command prints no `PASS/FAIL/SKIP/EXIT` line, so `review-stage` recorded no counts. The counts below come from the pytest summary in this cycle's gate log (`dev/bin/release-checks`, exit 0).

Verdict: 26 findings
Tests: 3327 passed (suite run this cycle)
