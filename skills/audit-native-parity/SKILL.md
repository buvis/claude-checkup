---
name: audit-native-parity
description: Use when checking whether your own hooks, wrappers or workflows now have a native Claude Code twin. Triggers on "audit native parity", "native twin", "fold bespoke code".
---

# Audit Native Parity

Compare your own hooks, wrappers and workflows with their native Claude Code
twins. The register lookup, the availability checks and the recommendations run
in `scripts/parity_report.py`. The skill is read-only: it changes no file.

## Step 1: Run the audit

Tell the user that the default run fetches the Claude Code settings schema over
the network. An offline default run fails. The script also runs
`claude --version`.

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/parity_report.py"
```

Per the script-failure contract in
`${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`, surface stderr and stop if it
exits non-zero.

| Flag | Effect |
|------|--------|
| `--config <dir>` | Config dir to enumerate. Default is the config dir (`~/.claude`). |
| `--register <file>` | Parity register. Default `references/parity-register.json` of this skill. |
| `--schema <file>` | Reads the settings schema from a file, so the run works offline. |
| `--json-only` | Prints one JSON object instead of the text report. |

The default register sits in the plugin cache, and an update replaces it. To keep
your edits, copy it to a place of your own and pass `--register <file>`.

The run reads the hook commands in `settings.json` and `settings.local.json`, and
the `*.workflow.js` files in the `workflows` dir. Plugin hooks and wrappers
outside the config dir are not enumerated.

## Step 2: Present the result

The text report shows a table of `component`, `twin`, `live`, `available`,
`verdict` and `recommendation`, then the tombstones, one line per finding and a
summary. The JSON object is
`{audit, claude_version, components, unclassified, findings}`.

- `setting` and `env` checks read the settings schema of the latest release, not
  the installed Claude Code. Only `min_version` is compared with the installed
  version, so `available: yes` can be wrong on an old install. `available: no`
  means that a check failed or that the entry declares no check. The verdict is
  then `none` and the recommendation `keep`.
- `live: no` means "not named in the settings hooks or the workflows dir", not
  "unused": a dispatcher can launch a script. Exec-form hook `args` are not
  scanned.
- `live: -` means that the component is a label, not a script name.

Each `fold` row has a tombstone. Its `decided_on` is a placeholder that the user
sets on the day of the fold. If `artifacts` is empty, add artifact globs before
you track the tombstone.

Findings follow `${CLAUDE_PLUGIN_ROOT}/reference/conventions.md`:

- `LOW`: a fold candidate, or a component to stop extending.
- `INFO`: an unclassified component, or a registered component with a twin that
  was not found in the config surface.

## How to proceed

- **fold**: the user folds the component into its twin. Nothing is applied.
- **stop-extending**: add no new features. Use the twin for new needs.
- **unclassified**: add a register entry.

Ask before any change.
