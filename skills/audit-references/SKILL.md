---
name: audit-references
description: >-
  Use when checking Claude config for dangling pointers: hook scripts, MCP
  matchers, Skill permissions, enabled plugins, skill dependencies. Triggers on
  "audit references", "find dangling references".
---

# Audit References

Follow every config pointer and report the ones that lead nowhere: hook scripts,
MCP matchers, `Skill` permissions, enabled plugins and skill dependencies. All
deterministic work runs in `scripts/references.py`; this skill runs it and
reports its findings. It never edits.

## Step 1: Run the audit

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/references.py"
```

Pass `--project-dir <repo>` to point at a specific repo's `.claude/` (default:
current directory). Pass `--config-dir <dir>` to audit another config dir
(default: `~/.claude`). Capture stdout JSON. Per the script-failure contract in
`reference/conventions.md`: if it exits non-zero, surface stderr and stop. Do not
fabricate findings.

The output is `{audit, header, scanned, findings, summary}`. `scanned` is
`{config_dir, project_dir, pointers}`. Each finding is
`{severity, title, fix, file, line, audit}`. For a `dangling` or
`could not verify` finding, `fix` holds the reason, not a command.

## Step 2: Present findings

Print `header` first, before anything else. It says what this audit does not
check.

Keep the findings in the order the script returns them, in these groups:

1. Input findings: every title that is neither `dangling ...` nor
   `could not verify ...`. The audit could not read something, so the results are
   incomplete. Say so.
2. `hook-script`
3. `mcp-matcher`
4. `skill-permission`
5. `enabled-plugin`
6. `skill-dependency`

Render one line for each finding:

```
- [SEVERITY] {title} ({file}:{line}) - {fix}
```

Omit `:{line}` when `line` is absent. Omit any group with no findings. End with
the `summary` counts.

When no finding is above INFO, print "References audit: clean." If INFO findings
exist, also print how many pointers could not be verified, so that clean never
hides them. An input finding is above INFO, so the result is then not clean.

## How to proceed

End the report with a `## How to proceed` section, as the last thing you print:

- Repair or remove each dangling pointer at its `file:line`.
- Check each "could not verify" entry by hand.
- Re-run the audit.

Leave out the steps that do not apply. If there are input findings, tell the user
to repair those inputs before the re-run. Do not edit any file yourself.

## Dependencies

- `scripts/references.py`, which also loads the shared modules in the plugin's
  lib folder and the audit-config scripts folder.
- [Audit conventions](../../reference/conventions.md): finding schema and
  script-failure contract.
