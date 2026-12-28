---
name: audit-frictions
description: Use when finding which tool errors and hook blocks recur in past transcripts, or which files thrash on edits. Triggers on "audit frictions", "hook blocks", "recurring errors".
---

# Audit Frictions

Mine past session transcripts for recurring tool errors, hook blocks and edit
thrash. The counting and findings run in `scripts/audit_frictions.py`. This skill
owns tool error events and edit thrash, while behavioral patterns stay with
`audit-sessions`. Only `is_error: true` tool results count, never raw string
presence (`scanned.string_presence_is_not_evidence` carries the note).

## Step 1: Run the audit

The JSON holds every error message whole and can exceed the Bash output limit
(about 25 MB on a busy machine), so redirect stdout to a file. Stderr stays
visible.

First create the file. `mktemp` makes it readable by its owner only and prints
its path:

```bash
mktemp "${TMPDIR:-/tmp}/audit-frictions.XXXXXX"
```

Shell variables do not persist between Bash calls, so paste the printed path
over `<file>` in the command below and in all three `jq` commands.

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/audit_frictions.py" > "<file>"
```

Per the script-failure contract in
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`, surface stderr and stop if it
exits non-zero.

| Flag | Effect |
|------|--------|
| `--days <n>` | Window to scan. Default 30. |
| `--project <text>` | Default: all projects. Keeps project directories whose name contains the text, after `/` and `.` become `-`. No match exits 1. |
| `--json-only` | Prints the JSON only and writes no report file. |

The file holds one JSON object `{audit, scanned, findings, summary, metrics}`.
Never print the whole file. Read it with `jq`:

```bash
jq '{summary, findings, scanned: (.scanned | .unreadable_files |= {count: length, first: .[:10]})}' "<file>"
```

```bash
jq 'def cut: if length > 1000 then "\(.[:500]) [... \(length - 1000) characters cut ...] \(.[-500:])" else . end; .metrics | {errors_by_tool, error_classes, edits_by_file, modified_since_read_files: .modified_since_read_files[:10], blocked_hooks: [.blocked_hooks[:10][] | .command |= .[:200]], raw_blocks: [.raw_blocks[:5][] | .message |= cut], messages: [.messages[:10][] | .message |= cut | .projects |= length]}' "<file>"
```

```bash
jq '.metrics.projects | to_entries | map({project: .key, errors: (.value.errors_by_tool | add // 0), error_classes: .value.error_classes, hook_blocks: ([.value.blocked_hooks[], .value.raw_blocks[]] | map(.count) | add // 0)}) | sort_by(-.errors) | .[:10]' "<file>"
```

The `jq` output cuts the middle of a message over 1000 characters and marks the
cut. The file holds it whole. Before you explain a cut message, read it whole,
for example with `jq -r '.metrics.messages[0].message' "<file>"`.

Without `--json-only`, the script also writes
`docs/dev/project-management/audit-results/audit-frictions-<YYYY-MM-DD>.md` under
the working directory and prints its path on stderr. A same-day run overwrites
it. Messages are verbatim tool output and can hold private data, so the user
reviews that report before committing or sharing it.

## Step 2: Present the result

Group findings by severity, most urgent first. Render each on one line as
`- [SEVERITY] {title} - {fix}`. Omit empty groups. A `fix` names the precedent
mechanism, not a command. Nothing here is destructive, so there is no consent
step.

An `INFO` "incomplete scan" finding means input was skipped, so the counts are
incomplete. Say so.

Then report the main metrics: errors by tool, error classes, contended and most
edited files, hook blocks, top messages and busiest projects. End with the
`summary` counts.

Delete `<file>` after the presentation, because it holds the messages whole.
