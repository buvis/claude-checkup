# Decision Audit Log: 00003-make-audits-fail-loud-on-unreadable-inputs-v1

PRD: `00003-make-audits-fail-loud-on-unreadable-inputs-v1.md`
Started: 2026-12-25T20:32:07Z
Completed: 2026-12-25T20:32:07Z
Autonomous: 44  |  Deferred: 2  |  Doubts: 0

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: master already emits the HIGH finding for a broken settings file through iter_mcp_sources, so the design text would report it twice

**Choice**: run() puts the finding into the shared problems list first, so it appears once, and adds the missing scanned.skipped entry

**Rationale**: the PRD acceptance asks for exactly one HIGH finding per broken file

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R1: Tasks 1 and 7 omit the required `lib/tests/test_skipped_input_contract.py`. Add tests for the shared rule, every Step 5 verdict condition, sampled session paths and absent fields in fast mode. `lib/tests/test_cleanup_contract.py` already tests this kind of prose

**Choice**: fix in the cycle 1 rework

**Rationale**: both tasks name the test file and it does not exist

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R2: The hook `is_file()` guard bypasses the new error handler when metadata access fails. An existing hook script inside an unsearchable directory aborts the audit with PermissionError on Python older than 3.14, and on 3.14 is reported as CRITICAL "hook script not found" with the advice to remove the dead hook entry, and is not listed in `scanned.skipped`. Handle metadata errors explicitly (the unreadable HIGH finding plus the skipped entry) and test through `check_hooks`, preserving the existing missing-script CRITICAL finding

**Choice**: fix in the cycle 1 rework

**Rationale**: reproduced: PermissionError on 3.9, false CRITICAL on 3.14

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R6: Step 5 can still print "Setup is clean" after an audit ends in FAIL. Step 1 records FAIL for an errored audit. A FAIL audit has no findings or skip fields, so none of the four conditions matches, and all of its inputs are unread. Add "If any audit has status FAIL: say which audit failed and that its inputs were not read."

**Choice**: fix in the cycle 1 rework

**Rationale**: small wording fix, two reviewers

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R7: `_load_settings` rebuilds the Finding that `_report_unparseable` builds (skills/audit-config/scripts/checks_security.py:70). The once-per-file dedupe works only while the two copies stay identical in every field. Reuse the existing constructor and deduplicate skipped paths independently of the wording

**Choice**: fix in the cycle 1 rework

**Rationale**: mechanical deduplication, two reviewers

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R8: The same deeply nested `refuse_read` fixture is copied into three new test files (test_audit_config_skipped.py:59, test_checks_hooks_unreadable.py:33, test_checks_secrets_unreadable.py:36), and each file repeats the `config` fixture. Move them to skills/audit-config/scripts/conftest.py

**Choice**: fix in the cycle 1 rework

**Rationale**: mechanical deduplication, two reviewers

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R9: The CHANGELOG says unparseable session files are "listed in one INFO finding", but the finding lists at most 10 paths. Say "counted, with up to 10 paths listed"

**Choice**: fix in the cycle 1 rework

**Rationale**: wrong changelog text, two reviewers

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R5: `claude_md.is_file()` can raise `PermissionError` before `_counts` handles it on supported Python versions before 3.14. The fallback also opens non-regular files, so a FIFO can block indefinitely. Use one guarded `stat()` to distinguish missing, inaccessible and non-regular paths. Read regular files once

**Choice**: fix in the cycle 1 rework

**Rationale**: reproduced: PermissionError on 3.9; the FIFO open is new in this diff

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R10: `_counts` and `_split_frontmatter` repeat the same read-and-except ladder. Extract one `_read_text(path)` helper and call it from both

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R11: audit-sessions still skips an unreadable or non-UTF-8 SKILL.md with a bare continue. The skill disappears from never_invoked and skill_unused with no finding, count or skipped entry

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R12: A broken .claude.json, .mcp.json, plugin.json or installed_plugins.json gets a HIGH finding but no `scanned.skipped` entry. A test locks the omission in (skills/audit-config/scripts/test_audit_config_skipped.py:318)

**Choice**: discard

**Rationale**: single-voice; the design limits scanned.skipped to settings files, hook scripts and CLAUDE.md files

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R13: Python 3.9 silently drops self-referencing links ending in `CLAUDE.md` or `SKILL.md` during glob discovery. Enumerate the parent directories and inspect the named inputs explicitly. Restore the removed regression case for both paths

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R14: Hook deduplication compares the entire entry. Two reads of the same script with different errors produce two entries. Deduplicate by `file` and test repeated references with different errors

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R15: `test_readable_file_is_counted` and `test_healthy_components_keep_their_exact_cost_and_class` exercise unchanged successful reads and pass against the old implementation. Combine these controls with the unreadable-path assertions

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R16: The oversized-integer test assumes that availability of `get_int_max_str_digits` means a 4301-digit integer is rejected. The configured limit can be higher or disabled. Set and restore a known limit for this test

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R17: The fail-first replay produced no results because its interpreter lacked pytest. Repeat it with the Python 3.14 environment and record which regression cases fail against the old implementation

**Choice**: discard

**Rationale**: single-voice; resolved in cycle 1: the replay was run with uv, 165 of 171 touched tests fail on the old code

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R18: The new sentence "`scanned.skipped` lists inputs that exist but were not scanned" overstates the list. A broken `.claude.json`, `.mcp.json` or plugin manifest gets only a HIGH finding. Name settings files, hook scripts and CLAUDE.md files in the sentence

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R19: A context audit with a non-empty `skipped` still shows PASS in the Step 2 dashboard, and the report saved in Step 4 does not contain the skipped paths. Only the Step 5 chat output names them

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R20: One unreadable script used by N hooks produces N identical HIGH findings and inflates summary.HIGH, while skipped holds one entry

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R21: One session line with an integer over 4300 digits raises ValueError, which iter_jsonl_numbered and parse_session do not catch. The whole session audit crashes instead of counting that file as unparseable

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R22: `test_full_pipeline_minimal_fixture` spans 56 lines and the file is over 800 lines. Both limits were exceeded before this PRD

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: Tasks 1 and 7 omit the required `lib/tests/test_skipped_input_contract.py`. Add tests for the shared rule, every Step 5 verdict condition, sampled session paths and absent fields in fast mode. `lib/tests/test_cleanup_contract.py` already tests this kind of prose

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: The hook `is_file()` guard bypasses the new error handler when metadata access fails. An existing hook script inside an unsearchable directory aborts the audit with PermissionError on Python older than 3.14, and on 3.14 is reported as CRITICAL "hook script not found" with the advice to remove the dead hook entry, and is not listed in `scanned.skipped`. Handle metadata errors explicitly (the unreadable HIGH finding plus the skipped entry) and test through `check_hooks`, preserving the existing missing-script CRITICAL finding

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: Step 5 can still print "Setup is clean" after an audit ends in FAIL. Step 1 records FAIL for an errored audit. A FAIL audit has no findings or skip fields, so none of the four conditions matches, and all of its inputs are unread. Add "If any audit has status FAIL: say which audit failed and that its inputs were not read."

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: `_load_settings` rebuilds the Finding that `_report_unparseable` builds (skills/audit-config/scripts/checks_security.py:70). The once-per-file dedupe works only while the two copies stay identical in every field. Reuse the existing constructor and deduplicate skipped paths independently of the wording

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: The same deeply nested `refuse_read` fixture is copied into three new test files (test_audit_config_skipped.py:59, test_checks_hooks_unreadable.py:33, test_checks_secrets_unreadable.py:36), and each file repeats the `config` fixture. Move them to skills/audit-config/scripts/conftest.py

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: The CHANGELOG says unparseable session files are "listed in one INFO finding", but the finding lists at most 10 paths. Say "counted, with up to 10 paths listed"

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: `claude_md.is_file()` can raise `PermissionError` before `_counts` handles it on supported Python versions before 3.14. The fallback also opens non-regular files, so a FIFO can block indefinitely. Use one guarded `stat()` to distinguish missing, inaccessible and non-regular paths. Read regular files once

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R1: Fail-open on unreadable directories. With `projects/<p>` or `projects/` at mode 000, the session, config-secrets and context audits all return empty results with `sessions_unparseable` 0 and `skipped` [], even with a `ghp_` token in that CLAUDE.md, because `glob` swallows PermissionError (reproduced; same lines cover checks_security.py:171 and audit_context.py:151)

**Choice**: discard

**Rationale**: settled deferral: same defect as R3 of cycle 1, already deferred

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R4: The rework added a `config` fixture to skills/audit-config/scripts/conftest.py:25, but this file still defines an identical one that shadows it. Delete the local fixture

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R5: An existing but unreadable `warden-audit.jsonl.1` is silently ignored, so audit-config emits a LOW "permission has no usage in the warden audit log" for a command recorded only in that file (reproduced). An unreadable live log is reported as "usage telemetry absent". Neither case is listed in `scanned.skipped`

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R6: An unreadable directory under `plugins/cache` crashes audit-context with PermissionError from an unguarded `iterdir`, instead of listing the path in `skipped` and reporting the rest (reproduced)

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R7: The Step 5 tests accept replacing `or` with `and` between the config and context skip conditions. Both pattern groups would still match, allowing a clean verdict when only one audit skipped inputs. Assert the disjunction explicitly and require the FAIL condition to start with `If any audit has status FAIL`.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R8: `lock_dir` skips five cases under root, including repeated references, omitted `skipped` and mixed accessible and missing scripts. Use `refuse_stat` for those behavioral tests and retain one real permission test. Remove the redundant filename parameterization.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R9: The metadata-error test claims the neighboring script is scanned, but a healthy script produces no finding whether scanned or ignored. Put the neighbor after the failing script and assert that its read occurs.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R10: The absent-file case compares two runs with identical inputs. Both could include a spurious zero-token global component and still pass. Assert that the global label is absent and use `_record_opens` to require zero open attempts for missing and dangling paths.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R11: `added[0]["tokens"] >= words` accepts a constant estimate of 900 for both fixtures, despite the stated scaling requirement. Assert the expected token counts of 39 and 1170 for the two inputs.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R12: `_load_settings` imports the private `_report_unparseable` from `checks_security`, the only underscore-prefixed cross-module import in non-test code. Rename it to `report_unparseable`

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R13: 0-byte session files are excluded from `sessions_unparseable` although `parse_session` returns None for them. The spec says to count every such None

**Choice**: discard

**Rationale**: single-voice; the approved design keeps a readable empty session file silent

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R14: A wrongly typed hooks block (for example `hooks.PreToolUse` as an object, not a list) is skipped with no finding and no `skipped` entry, so a curl-pipe-to-sh hook inside it yields a clean config report (reproduced)

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R15: A non-object `mcpServers` produces an INFO "not scanned" finding with no `skipped` entry, so audit-claude-config Step 5 can still print "Setup is clean" over it

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: R16: The incremental replay reports one test file that failed collection. Identify it with `pytest --collect-only` against the overlaid base, supply any required shared fixtures and replay its regression cases to distinguish assertion failures from collection errors.

**Choice**: discard

**Rationale**: single-voice; resolved in cycle 2: replay with the shared conftest collects every file, 14 regression cases fail on the old code

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: The new test copies `normalize`, `heading_lines` and `split_blocks` verbatim from lib/tests/test_cleanup_contract.py:98. Replace the three definitions with `from test_cleanup_contract import heading_lines, normalize, split_blocks`, or move them to a shared lib/tests helper

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T20:32:07Z

**Decision**: The new `ValueError` branch for invalid hook paths has no regression test. Inject `ValueError` through `refuse_stat` and assert the intended CRITICAL missing-script finding with no skipped entry.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [deferred] 2026-12-25T20:32:07Z

**Decision**: An unreadable directory is dropped silently by every glob. Reproduced with chmod 000 on `projects/<p>`, which holds a CLAUDE.md with a GitHub token, a memory file and a session: audit_config gives 0 findings and empty skipped, audit_context gives no components and empty skipped, and analyze gives 0 sessions and sessions_unparseable 0. An unreadable `projects/` or `skills/` root does the same

**Choice**: deferred

**Rationale**: deferred by review-close

### [deferred] 2026-12-25T20:32:07Z

**Decision**: A broken or unreadable installed_plugins.json makes every plugin skill, agent and command vanish from the context audit with an empty `skipped`, so the totals are understated and the report looks complete. `read_installed_plugins` returns an empty dict and its docstring says "the caller reports that" (lib/plugins.py:38), but this caller does not. `load_skill_inventory` in audit-sessions (skills/audit-sessions/scripts/parser.py:320) drops all plugin skills in the same way

**Choice**: deferred

**Rationale**: deferred by review-close
