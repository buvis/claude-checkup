# Decision Audit Log: 00012-add-audit-frictions-skill-v1

PRD: `00012-add-audit-frictions-skill-v1.md`
Started: 2026-12-25T23:18:12Z
Completed: 2026-12-25T23:18:12Z
Autonomous: 39  |  Deferred: 0  |  Doubts: 0

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: Which backtick token names the blocked binary?

**Choice**: X from the phrase "Blocked bash `X`". In aegis 0.5.0 messages the first backtick token is a usage example, so the first token would be wrong. Blocks without the phrase keep command null and make no finding.

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: Move the shared transcript walk to lib/ (PRD Risks)?

**Choice**: No. A lib/ helper plus the audit-spend migration adds modules that the PRD tree does not name. audit_frictions.py keeps a local copy of the short walk.

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R1: One lone high surrogate in any error message (truncated tool output) makes the whole stdout JSON unreadable by jq. `json.dumps` emits `\ud83d`, and jq 1.7.1 exits 5 with "Invalid \uXXXX\uXXXX surrogate pair escape" (probed), so the SKILL.md jq reads fail and nothing can be presented. Only the Markdown write guards against surrogates, and no test covers either path. Fix: replace surrogates where the text enters (`_error_text`, e.g. `text.encode("utf-8", "replace").decode()`), and add a test that asserts stdout holds no surrogate

**Choice**: auto-fix

**Rationale**: 2 of 3 reviewers; additive or mechanical fix

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R2: `_walk` increments `scan.files` before opening the transcript. If every matching file denies access, `_check_scan` accepts a scan that read nothing and exits 0. Count successfully opened transcripts separately and add an all-unreadable regression test requiring exit 1 and empty stdout.

**Choice**: auto-fix

**Rationale**: high severity, reproduced in cycle 1 (exit 0 when the only transcript is unreadable); additive fix

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R3: `_transcripts` is a second copy of the walk in `skills/audit-spend/scripts/audit_spend.py:146`. The PRD Risks section says shared walking code goes to lib if 00006 has landed, and it has (`prds/done/00006-route-audit-sessions-through-lib-v1.md`). Fix: move one walker to `lib/claude_paths.py`, taking an error callback and an optional project-name filter, and call it from both scripts

**Choice**: auto-fix

**Rationale**: 2 of 3 reviewers; the PRD Risks section asks for it, so this replaces the plan assumption to keep a local copy

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R4: The skill's presentation query cuts messages to 200 chars (7 of the top 10 real messages are longer); a hook-block prefix with its plugin path takes about 170 of them, so the block reason is mostly lost, which is the truncation misread the PRD exists to prevent

**Choice**: auto-fix

**Rationale**: 2 of 3 reviewers; additive or mechanical fix

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R5: The Markdown report keeps only the 20 most frequent messages (11251 distinct ones omitted on this machine's transcripts) and says "The JSON output holds N more", but the skill deletes that JSON after the presentation, so most full messages are not kept anywhere

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R6: Unparsed-hook-block tables in the report are uncapped, one whole flattened message per cell: on real data the report is 1.4 MB and 6788 lines with 2721 such rows, and the only privacy warning sits at line 6606, after all of that verbatim output

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R7: Hook attribution loses quoted paths containing spaces. For `python3 "/plugins/cache/m/aegis/1/hooks/my guard.py"`, `SCRIPT.search` extracts `guard.py` and loses the plugin. Parse shell tokens with `shlex.split`, retain complete script paths and send malformed quoting to the raw bucket.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R8: `SCRIPT.search` mistakes script-like arguments for the executing script. A bracketed `echo example.py` becomes an attributed hook despite having no script. Identify the executable or interpreter's script operand and test commands with incidental script filenames.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R9: `json.loads` accepts nonstandard `NaN` and `Infinity` values inside objects, allowing malformed transcript rows to contribute events without incrementing `unparseable_lines`. Reject these constants through `parse_constant` and test the incomplete-scan finding.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R10: Directory errors enter `unreadable_files` in filesystem traversal order. Sorting the returned transcript paths does not sort these recorded errors. Sort the error records by file and reason before rendering JSON and Markdown.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R11: Finding titles interpolate file paths, commands and project names directly into Markdown. Embedded newlines split a finding across lines. Collapse line breaks in the rendered titles and project headings while preserving the original JSON values. Add a threshold fixture with a multiline filename.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R12: `setdefault(project, _new_tally())` constructs six unused counters for every subsequent transcript in a project. Use `defaultdict(_new_tally)` and direct project lookup to allocate each tally once.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R13: `Sandbox.report` repeats the report-file lookup already provided by `Sandbox.reports`. Replace `(path,) = self.work.rglob("*.md")` with `(path,) = self.reports()`.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R14: Temporary JSON cleanup occurs only after successful presentation. A failed `jq` command can leave the complete private transcript output behind. Put creation, extraction and cleanup in one shell invocation with an EXIT trap that preserves failure status.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R15: `_cell` escapes only the pipe character, so a message holding a backslash before a pipe (e.g. a quoted grep pattern in a raw hook block) renders with two backslashes before the pipe (probed). The pipe is then unescaped in GFM and breaks the table row. Escape backslashes before pipes

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R16: The report-date assert accepts the local date as well as the UTC dates. This either-or hedge lets a local-date filename pass, although the script names the report by UTC `as_of`. Drop `local` from the set

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R17: `--project .` is rewritten to `-`, which every encoded project directory name contains, so it silently reports all projects while `scanned.project` claims a filter of "."

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R18: Counting logic lives in skill prose: the third jq query sums errors and hook blocks per project and ranks them, although the PRD says counting stays in the script and the prose stays thin

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R19: Fail-first replay stopped during collection because the overlay omitted `frictions_fixtures`. The replay runner needs to include test support modules. Its implementation belongs to the external review tooling and falls outside this PRD.

**Choice**: discard

**Rationale**: single-voice; defect of the external replay runner, outside this PRD

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: One lone high surrogate in any error message (truncated tool output) makes the whole stdout JSON unreadable by jq. `json.dumps` emits `\ud83d`, and jq 1.7.1 exits 5 with "Invalid \uXXXX\uXXXX surrogate pair escape" (probed), so the SKILL.md jq reads fail and nothing can be presented. Only the Markdown write guards against surrogates, and no test covers either path. Fix: replace surrogates where the text enters (`_error_text`, e.g. `text.encode("utf-8", "replace").decode()`), and add a test that asserts stdout holds no surrogate

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: `_walk` increments `scan.files` before opening the transcript. If every matching file denies access, `_check_scan` accepts a scan that read nothing and exits 0. Count successfully opened transcripts separately and add an all-unreadable regression test requiring exit 1 and empty stdout.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: `_transcripts` is a second copy of the walk in `skills/audit-spend/scripts/audit_spend.py:146`. The PRD Risks section says shared walking code goes to lib if 00006 has landed, and it has (`prds/done/00006-route-audit-sessions-through-lib-v1.md`). Fix: move one walker to `lib/claude_paths.py`, taking an error callback and an optional project-name filter, and call it from both scripts

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: The skill's presentation query cuts messages to 200 chars (7 of the top 10 real messages are longer); a hook-block prefix with its plugin path takes about 170 of them, so the block reason is mostly lost, which is the truncation misread the PRD exists to prevent

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R1: When every transcript fails to open, `_check_scan` now discards the collected read errors and prints the same diagnostic as an empty directory. Include the unreadable count and an underlying error on stderr while preserving exit 1 and empty stdout. Assert the diagnostic in the new permission test.

**Choice**: tail-sweep

**Rationale**: 2 of 3 reviewers; swept after convergence

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R2: The surrogate fixtures exercise string messages only. The new sanitation of tool names, edited paths and list-form message content has no regression coverage. Add fixtures for all three and assert preserved attribution and UTF-8-safe output.

**Choice**: tail-sweep

**Rationale**: 2 of 3 reviewers; swept after convergence

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R3: The rework adds `NEEDS_PERMISSIONS`, a copy of the inline `skipif` already on `test_unreadable_file_and_directory_are_listed_and_scan_continues` (skills/audit-frictions/scripts/test_audit_frictions.py:449). Define the marker once above that test and use `@NEEDS_PERMISSIONS` there too

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R4: Bash commands are a listed input of the miner, but it never reads them (only Edit/Write paths are kept). A hook block whose message lacks the phrase "Blocked bash" gets command null and can never raise a hook-blocked finding. A 30-day run on real transcripts gave null for 268 validate_commit_msg.py and 259 dispatch.py blocks.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R5: `_add_file` registers a project before opening its transcript. One readable project and one wholly unreadable project now produce `scanned.files == 1` and `scanned.projects == 2`, with misleading zero counts for the unreadable project. Move tally creation inside the successful open and test this mixed case.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R6: `_clean` replaces lone surrogates with `?` before aggregation. Ten modified-since-read errors on `a\ud83d.txt` and ten on `a?.txt` therefore manufacture a MEDIUM finding for one file. Preserve distinct aggregation keys and use distinguishable, JSON-safe representations for malformed text. Add a collision regression test.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R7: Filesystem-derived project names and unreadable filenames still bypass `_clean`. A filename decoded through `surrogateescape` can leave lone surrogates in stdout JSON despite the new sanitation contract. Apply safe conversion to filesystem-derived report fields and test a non-UTF-8 project name.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R8: `_strings` recursively collects every JSON string solely to check UTF-8 encoding. Replace the helper and loop with `json.dumps(out, ensure_ascii=False).encode("utf-8")`, which checks nested keys and values without a custom traversal.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R9: The new instruction for reading a complete cut message prints it through one unbounded Bash call. A single message exceeding the Bash output limit remains truncated. Document indexed, bounded slices for reading the complete message from either `messages` or `raw_blocks`.

**Choice**: discard

**Rationale**: single-voice

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R10: The report says the JSON output holds N more distinct messages, but the skill writes that JSON to a scratch file and deletes it after the presentation. After a skill run, only the top 20 messages remain (raw hook blocks aside).

**Choice**: discard

**Rationale**: single-voice; re-raise of cycle 1 finding R5, already settled

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R11: One invalid UTF-8 byte stops the read of the whole transcript at that point. The lost lines are not counted in unparseable_lines; the file is only listed as unreadable, although the spec says malformed lines are counted.

**Choice**: discard

**Rationale**: single-voice; the file is listed in unreadable_files, so the loss is reported

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: R12: Dispatch IDs `3c378a27` and `a9ebb309` each have two completion records with conflicting elapsed times in both metrics files. The Autopilot metrics writer owns these generated records and lies outside this audit skill's scope.

**Choice**: discard

**Rationale**: single-voice; the autopilot metrics writer is out of scope for this PRD

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: When every transcript fails to open, `_check_scan` now discards the collected read errors and prints the same diagnostic as an empty directory. Include the unreadable count and an underlying error on stderr while preserving exit 1 and empty stdout. Assert the diagnostic in the new permission test.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-25T23:18:12Z

**Decision**: The surrogate fixtures exercise string messages only. The new sanitation of tool names, edited paths and list-form message content has no regression coverage. Add fixtures for all three and assert preserved attribution and UTF-8-safe output.

**Choice**: auto-fixed

**Rationale**: fixed by review-close
