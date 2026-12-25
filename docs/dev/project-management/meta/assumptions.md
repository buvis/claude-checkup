# Assumptions (PRD 00003-make-audits-fail-loud-on-unreadable-inputs-v1)

## 1: State the skipped-input contract in reference/conventions.md

- Ivan: none on content. He skipped the `lib/tests` run because his brief forbids whole-directory runs; the orchestrator ran `lib/tests/test_cleanup_contract.py` (71 passed).
- Orchestrator: the task carried `qwen_eligible: true`, but it went straight to Claude Haiku with no qwen preflight. This skipped the routing table; the attempt records `preflight_outcome: null`.

## 2: `_load` error channel and `scanned.skipped`

- The order of `scanned.skipped` is unspecified. The tests sort it.
- An empty settings file counts as invalid JSON.
- A broken `.claude.json`, `.mcp.json` or plugin manifest gets no `skipped` entry (design scope: settings files only).
- The SKILL.md prints the skipped entries after the findings and before the summary.
- No test asserts the return value of `main()`.
- Review (LOW, not fixed): `_load_settings` builds the same Finding as `checks_security._report_unparseable`, and the dedupe needs the two copies to stay identical.
- Orchestrator: the `sonnet-run.sh` review lane failed on the Keychain login, so a native Sonnet worker ran the review with the same prompt. Later tasks use the native worker directly.

## 3: Report unreadable hook scripts in the config audit

- A directory in place of a hook script still gives CRITICAL "hook script not found", with no `skipped` entry. The design keeps that branch unchanged. The first test version asked for the opposite and was corrected.
- One `skipped` entry per script: an entry with the same file and reason is not added again. This also covers a script shared by several settings files.
- The number of findings for a script that several hooks reference is not pinned.
- Existing limit, not fixed: `check_hooks` calls `script.is_file()` outside a `try`. On Python older than 3.14, a script in a directory without search permission would likely crash the audit (read from the code, not tested).
- Review (LOW, not fixed): `str(script)` is built three times in `_scan_script`.

## 4: Report unreadable CLAUDE.md files in the secrets scan

- The order of findings and new `skipped` entries across files is not pinned. An existing entry stays first.
- `CLAUDE.md.bak` and `projects/*/CLAUDE.local.md` are not scanned.
- The tests do not check the `audit` and `fix` values of the secret findings.
- Review (LOW, not fixed): the `refuse_read` test fixture nests deeper than four levels. `test_checks_hooks_unreadable.py` has the same fixture, so a shared copy in `conftest.py` would fix both.

## 5: Count unparseable session files

- A missing projects directory gives count 0. A file that holds only a newline counts as unparseable.
- `sessions_total` keeps its meaning: analyzed sessions only.
- The tests do not say whether a session without timestamps lands in `sessions` or in the short count. They pin only that it is not unparseable.
- SKILL.md: `scan_gap` findings appear only in the Step 4 header. The contract implies this but does not state it.
- Review (LOW, not fixed): `discover_sessions` could collect all bad paths in one list and slice it, instead of a counter and a capped list.
- Review (LOW, not fixed): the CHANGELOG bullet says the files are "listed" in the finding, but the finding lists at most 10 paths.

## 6: List unreadable components in the context audit

- A global `CLAUDE.md` that is a directory or a symlink loop is listed in `skipped`. The contract does not name this case; the common rule covers it, and the orchestrator added a test.
- `skipped` keeps scan order (memory, user skills, plugins). The tests sort it.
- An `OSError` without an errno also counts as unreadable.
- Existing limit, not fixed: on Python 3.9, `glob` does not return a symlink loop at `projects/*/CLAUDE.md`, so that loop stays silent there. The same glob form is used for `skills/*/SKILL.md`. The orchestrator removed Tess's test case for it; the directory case for the same path stays.
- Existing limit, not fixed: a parent directory that cannot be listed is not reported.
- Review (LOW, not fixed): `_counts` and `_split_frontmatter` repeat the read rule, and `_prose`, `_authored` and `_agent` repeat the skip block.
- Review (LOW, not fixed): `claude_md.is_file()` runs before the read and can raise `PermissionError` on Python below 3.14 when stat is denied (read from the code, not tested). Swapping the two operands would fix it.
- Reflow tripwire: 22 hunks in `audit_context.py`. They are the threaded `skipped` argument, not a reformat.

## 7: Stop the full audit from calling an incompletely read setup clean

- Docs-only: the task names `lib/tests/test_skipped_input_contract.py`, but that file does not exist and the design plans no test for Step 5. No test covers the new wording.
- The orchestrator corrected Ivan's wording: "Otherwise" could bind to the last bullet only, and context `skipped` entries have no reason to print.
- "The count of the rest" means `sessions_unparseable` minus the sampled paths.

## 8-11: Review cycle 1 rework

- 8: the Step 5 FAIL rule is its own line above the clean verdict. Review (LOW, not fixed): `heading_lines` name, and `step_5_blocks()` read twice in the new test.
- 9: a `ValueError` from `script.stat()` (NUL byte in the path) still counts as "not found"; no test covers it. Review (LOW, not fixed): private `_report_unparseable` imported across modules; one redundant parametrize.
- 10: "never opened" is measured on `io.open` and `builtins.open`, not `os.open`.
- 11: `test_audit_config.py` keeps its own older `config` fixture.
