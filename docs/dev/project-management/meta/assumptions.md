# Assumptions (PRD 00009-fix-false-audit-signals-v1)

## 1: Newest of index stamps and transcript mtimes in `last_session_date`

- Tess: the test platform can create symlinks. The exact 90-day threshold is not tested (200 days idle is dormant, 1-2 days is not).
- Tess: a resolvable project dir with only `projectPath` in its index gives no finding.
- Orchestrator: the external reviewer runner could not authenticate (twice); the native `autopilot:pat` agent did the review: one LOW, not applied.

## 2: Memory staleness on missing cited paths

- Tess: the token in the title is the text as written after suffix stripping, not the expanded path. A trailing `/` stays.
- Tess: when a line repeats a reported token and adds a new missing one, the new one gets the `cited as:` title.
- Tess: `file` uses the config path as passed. The contract sets no `file`/`line` for the age finding and no finding order, so tests do not pin them.
- Tess: `/usr`, `/var` and `/etc` exist on the test host; `/api-gone-xyz` does not.
- Ivan: lines are split on `\n` only. A `#anchor` is stripped only when no `/` follows the `#`.
- Ivan: `~/My/` (trailing slash) is reported even when `~/My Notes` exists.
- Orchestrator: native `autopilot:pat` review again; four LOW findings (names, duplicate test helpers, one shadowed loop variable), not applied.

## 3: Move instead of `rm -rf` in the orphan project config fix

- Tess: the source path and the trash path use the config path as passed, not resolved. Only the archive sibling is resolved.
- Tess: the old code fails these tests on `fix`; the severity, title and file assertions come after it and were not seen on their own.
- Ivan: the wording of the two SKILL.md Step 2 paragraphs is his, within the stated rules.
- Orchestrator: the fix uses plain `mv`, as the design contract says; `reference/conventions.md` asks for `mv -n`, and SKILL.md sends whoever runs the move there.
- Orchestrator: native `autopilot:pat` review; two LOW findings (one `mv` string built twice, archive lookup inside the loop), not applied.
