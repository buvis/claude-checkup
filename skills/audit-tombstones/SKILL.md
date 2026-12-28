---
name: audit-tombstones
description: Use when checking whether components you retired are still on disk or still registered in Claude Code settings. Triggers on "audit tombstones", "retired components", "leftover hooks".
---

# Audit Tombstones

Report components that you retired but that are still on disk or still
registered in settings. The checks run in `scripts/tombstones.py`. The skill is
read-only: it reports survivors and never deletes. The user decides.

## Step 1: Run the audit

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/tombstones.py"
```

Per the script-failure contract in
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`, surface stderr and stop if it
exits non-zero. Exit 1 means that the register could not be read: the audit is
FAIL.

| Flag | Effect |
|------|--------|
| `--register <file>` | Tombstone register. Default `~/.local/state/claude-checkup/tombstones.json`. |
| `--config-dir <dir>` | Config dir whose settings are read. Default is the config dir (`~/.claude`). |
| `--project-dir <dir>` | Project whose `.claude` settings are read. Default is the current directory. |
| `--manifest` | Print a fix manifest as JSON in place of the report, for the fix-findings skill. A check that could not finish is named on stderr. |

## The register

The plugin ships only
`references/tombstones.example.json` and never reads it as the register. To
start, copy the example to `~/.local/state/claude-checkup/tombstones.json` and
edit it. Creating or editing the live register is a change, so ask the user
first. The one upkeep duty is to add an entry at each retirement.

The register is a JSON list. Each entry has this form:

```json
{"name": str, "decided_on": "YYYY-MM-DD", "successor": str, "artifacts": [str, ...]}
```

Each artifact is a pattern:

- An absolute path or glob. `*`, `?` and `[...]` match inside one segment. There
  is no `**`.
- A bare name. It is matched only against the basename in settings commands and
  checks no files. Give each entry a path pattern as well.

## Step 2: Present the result

The script prints one of these:

- `no tombstones tracked`: the register is missing or empty.
- One green line: no survivors.
- A report with one line per finding, a summary and a `## How to proceed` block.

A `tombstone check incomplete` INFO finding means that the result is not a clean
pass.

Do not read green as more than it is. These are not scanned:

- plugin `hooks.json`
- `mcpServers`
- hook `matcher` strings
- managed settings
- other command-valued keys such as `apiKeyHelper`
- relative hook commands
- commands that build a path at run time
- a path inside a list, such as `PATH=/gone/tool:/usr/bin`
- a path joined to a short option, such as `-f/gone/tool`

Two limits of the settings check:

- In a settings command, a wildcard does not match a path segment that holds one
  of `();<>|&`. Write such a segment out in full in the artifact.
- A quoted word with spaces is read both as one path and as a nested command. A
  doubtful survivor can appear. It is shown, never hidden.

Ask before any change.
