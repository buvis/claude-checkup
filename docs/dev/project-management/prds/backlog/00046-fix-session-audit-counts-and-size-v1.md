---
design: skip
eligibility: test -f docs/dev/project-management/prds/done/00018-fix-audit-accuracy-and-add-dimensions-v1.md && test -f docs/dev/project-management/prds/done/00042-mask-secrets-in-audit-output-v1.md && test -f docs/dev/project-management/prds/done/00043-offer-safe-plugin-cleanup-v1.md
default_model: sonnet
model_tier_rationale: small edits with exact patterns, field names and limits, each held by a named test
---
# The session audit calls used skills unused, misses long commands, and prints more than a model can read

Source: agoge runs of 2026-12-27: findings 12 (high, verified, walter), 15 (high, verified, peggy), 34 (medium, verified, peggy) of 78 in `docs/dev/project-management/audit-results/agoge-2026-12-27.md`.

## Problem

- A skill that the user starts with `/name` leaves a command record, which the audit skips. On the author's history two skills (assess-evolution and brush) are listed as never invoked, although they were started by command. A user can delete a skill that is in use.
- The audit cuts a tool input to 200 characters before it takes the command out of it. The cut text is not valid JSON, so most command rules do not match. On the author's history 117,126 of 248,510 Bash inputs are longer than that.
- Each finding lists every session id. The output on the author's history has 1.6 MB, of which 1.1 MB is ids, and the skill tells the model to read all of it.

## Solution

Count command records of known skills, keep the full command beside the short text, and print a count with at most five ids.

## Requirements

### Must have
- A user record whose text starts with `<command-` and holds `<command-name>/<name></command-name>` counts as one start of the skill `<name>`, when that name is in the skill inventory. The slash is optional. A name that is not in the inventory, such as `/clear`, is ignored.
- Such a start is in `skill_usage.invoked`, and the skill is not in `never_invoked` and has no `skill_unused` finding.
- A slash command does not count as a prompt, and it does not set `follows_skill`.
- The command rules see the whole command of a Bash call, also of a call that was rejected. The snippets keep their limit of 150 characters.
- Each finding has `session_count` and `project_count`, and its `sessions` and `projects` lists hold at most 5 entries. For the finding about files that cannot be read, `session_count` is `details.count`, `project_count` counts the projects of its sample, and its `evidence` keeps 10 entries.
- The fields of `scanned` and `skill_usage` stay.

### Nice to have
- None.

## Implementation

### Module: session audit
- **Location**: `skills/audit-sessions/scripts/parser.py`, `skills/audit-sessions/scripts/analyze.py`, `skills/audit-sessions/scripts/test_parser_lib.py`, `skills/audit-sessions/scripts/test_analyze.py`, `skills/audit-sessions/scripts/test_analyze_rule_titles.py`, `skills/audit-sessions/scripts/test_analyze_unparseable.py`, `skills/audit-sessions/scripts/test_inventory.py`, `skills/audit-sessions/SKILL.md`, `CHANGELOG.md`
- **Responsibility**: count what was used, see whole commands, print a bounded report
- **Exports**: `SessionData` gets `command_names: tuple[str, ...] = ()` and `ToolCall` gets `command: str = ""`, both as last fields. `command` is empty for each tool other than Bash and for an input that is not an object
- New symbols: `command_names`, `MAX_LISTED`, `session_count`, `project_count`, `test_slash_command_counts_as_an_invocation`, `test_unknown_slash_command_is_ignored`, `test_rule_sees_a_command_over_200_characters`, `test_rejected_command_is_still_counted`, `test_findings_list_at_most_five_sessions_and_projects`
- **Risk**: rule counts rise between versions, because long commands are now seen. All commands of the author's 30 days are 46 MB, so they fit in memory.

### Dependencies
- session audit: No dependencies (foundation)

## Test Strategy

Run a test file with `uv run --with pytest python -m pytest <file> -q`. The command record on a real history looks like this: `<command-message>brush</command-message>`, a line break, `<command-name>/brush</command-name>`.

Evidence of the findings, as the runs recorded it:

```text
Report agoge-2026-12-27.md, finding 12. **Evidence** (verified, confirmed). A 13-row session that started with a `/deploy` record gave `never_invoked: ['deploy', 'lint']` and `Skill 'deploy' never invoked despite trigger matches`. The record shape comes from a fixture.

Report agoge-2026-12-27.md, finding 15. **Evidence** (verified, confirmed). Four `grep` calls of 185 characters gave `bash_grep, 4`. Four of 186 characters gave nothing; 243 and 989 gave nothing too. Only the `grep` rule was measured.

Report agoge-2026-12-27.md, finding 34. **Evidence** (verified, confirmed). 500 sessions gave 282,104 bytes, 8,000 gave 4,242,122. Of the latter, 83% is lists of ids. No budget is stated. That a model gets cut text is an inference.
```

## Tasks

### Phase 0: Fix
- [ ] Add the two slash-command tests, watch the first fail, then collect `command_names` in `_SessionBuilder.consume` and count them in `detect_unused_skills`. Acceptance: `uv run --with pytest python -m pytest skills/audit-sessions -q -k slash_command` passes.
- [ ] Add `test_rule_sees_a_command_over_200_characters` (a long command that starts with `grep`) and `test_rejected_command_is_still_counted`, watch the first fail, then store the command in `_add_tool_call`, masked like the short text, and use it in `detect_rule_violations`. Keep it in `_mark_rejection_if_error`: rebuild the call with `dataclasses.replace`. Remove `_extract_bash_command`, which has no other use (depends on: previous task). Acceptance: `uv run --with pytest python -m pytest skills/audit-sessions -q -k "over_200 or rejected or rule"` passes.
- [ ] Add `test_findings_list_at_most_five_sessions_and_projects`, watch it fail, then add both counts and cut both lists to `MAX_LISTED = 5` in `analyze`, after the finding about unreadable files is added (depends on: previous task). Change `_expected_finding` in `test_analyze_unparseable.py` to match. Acceptance: `uv run --with pytest python -m pytest skills/audit-sessions -q` passes.
- [ ] Update the finding schema in `skills/audit-sessions/SKILL.md`: name `session_count` and `project_count`, and say that the lists hold at most 5 examples. Use the counts wherever the text counts sessions (depends on: previous task). Acceptance: `rg -c "session_count" skills/audit-sessions/SKILL.md` prints 2 or more, and `rg -F "len(sessions)" skills/audit-sessions/SKILL.md` finds nothing.
- [ ] Add to `CHANGELOG.md` under Fixed: "- **audit-sessions**: a skill started with a slash command is no longer listed as never invoked, and the command rules now see commands over 200 characters, so their counts can rise." and under Changed: "- **audit-sessions**: each finding now gives `session_count` and `project_count` and lists at most 5 of each, so the output is much smaller." (depends on: previous tasks). Acceptance: `rg -c "started with a slash command is no longer listed|and lists at most 5 of each" CHANGELOG.md` prints 2.

## Success Criteria

- The checks of all tasks pass, and `dev/bin/release-checks` passes.
