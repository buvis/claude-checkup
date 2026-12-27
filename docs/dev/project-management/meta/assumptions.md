## 1: Fix skill instruction text (R1, R2, R7)

- Ivan: the `CLAUDE_CONFIG_DIR` sentence and the native Glob sentence sit together in one short paragraph right after the `bash` fence.
- Ivan: the new CHANGELOG bullets go at the top of the existing `Fixed` list.

## 2: Add dead reference check (R8a) with scanner and skill discovery

- Orchestrator: `discover_skills` returns skill directories, not SKILL.md paths.
- Tess: `<p>` in the title is the word after punctuation, line-number and anchor stripping, with the placeholder not expanded.
- Tess: the `<`, `*`, `{` skip also applies to words without a placeholder.
- Tess: the CHANGELOG finding names the CHANGELOG.md path and has no line.
- Ivan: inline code spans are matched within one line; a span that wraps over lines is not read.
- Ivan: frontmatter that never closes is read as body.
- Ivan: a `ValueError` on an existence check (NUL byte) is treated like `OSError`: no finding.
- Ivan: a CHANGELOG.md is reported even when SKILL.md cannot be read.

## 3: Add non-executable script check (R4)

- Tess: the finding names the script file and has no line; one finding per script, however many lines run it.
- Ivan: the first word is the first whitespace-separated token, so a quoted path that holds a space is not matched (reviewer LOW, left open).
- Orchestrator: a NUL byte in a command word is no match (added with a test).

## 4: Add denied instruction check (R8b)

- Orchestrator: a hit on a line joined by a trailing backslash reports the first physical line; a join never crosses a fence end.
- Tess: a missing `prefer_tools.py` under an active aegis install gives the unreadable INFO; a missing settings.json gives no note.
- Ivan: with several aegis installs, each unreadable hook gets its own INFO that names that hook.
- Ivan: non-string entries in `permissions.deny` are skipped without a note.
- Ivan: if a hook assigns `DENY` more than once, the last assignment wins.
- Ivan: splitting a command into segments ignores quotes, as the contract says; a quoted string over a continuation is not tracked.

## 5: Add listing budget check (R8d), run and CLI

- Orchestrator: the tests live in `test_authoring_run.py`, because `test_authoring_checks.py` is at the 800-line limit.
- Tess: a `null` budget fraction is invalid, not unset; a fraction in settings.local.json is ignored.
- Ivan: the budget check is skipped whenever the settings note fires, also for a wrongly shaped `permissions` or `permissions.deny`.
- Ivan: a SKILL.md that cannot be read counts as an unreadable description.
- Ivan: a manifest with no `plugins` key is not noted as unreadable (reviewer LOW, left open).

## 6: Wire check_authoring.py into the audit-authoring skill

- Ivan: the drop rule for dead-path hits is stated once, with no example per case; the wording of the plugin-cache sentence is his.
